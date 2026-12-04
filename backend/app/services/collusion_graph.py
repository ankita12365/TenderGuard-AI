"""
Collusion Network & Temporal Embedding Drift Cartel Explorer.
Implements:
1. Dynamic time-decayed co-bidding graph: w(e_uv, t) = sum exp(-ln(2)/T_half * (t - t_k)).
2. Louvain community modularity clustering to isolate structural cartels.
3. Temporal Embedding Drift: identifies emerging cartels whose coordination distance shrinks across consecutive quarters.
"""
from __future__ import annotations
import math
import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Optional
import networkx as nx
from sqlalchemy.orm import Session

from app.models.tender import Tender
from app.models.vendor import Vendor
from app.models.bid import Bid
from app.models.vendor_relationship import VendorRelationship

logger = logging.getLogger(__name__)

HALF_LIFE_DAYS = 180.0
LAMBDA_DECAY = math.log(2) / HALF_LIFE_DAYS


def build_collusion_network(
    db: Session,
    department: Optional[str] = None,
    min_co_bids: int = 1,
    time_decay: bool = True,
) -> dict[str, Any]:
    """
    Constructs the dynamic time-decayed co-bidding graph and runs Louvain modularity
    and temporal drift analysis.
    """
    # 1. Fetch vendors
    vendors = db.query(Vendor).all()
    vendor_map = {v.id: v for v in vendors}

    # 2. Fetch tenders & bids
    t_query = db.query(Tender)
    if department and department != "all":
        t_query = t_query.filter(Tender.department == department)
    tenders = t_query.all()
    tender_map = {t.id: t for t in tenders}
    tender_ids = list(tender_map.keys())

    if not tender_ids:
        return {"nodes": [], "links": [], "emerging_cartels": [], "clusters": [], "stats": {}}

    bids = db.query(Bid).filter(Bid.tender_id.in_(tender_ids)).all()
    bids_by_tender = defaultdict(list)
    vendor_bid_counts = defaultdict(int)
    vendor_win_counts = defaultdict(int)

    for b in bids:
        bids_by_tender[b.tender_id].append(b)
        vendor_bid_counts[b.vendor_id] += 1
        if b.is_winner:
            vendor_win_counts[b.vendor_id] += 1

    # 3. Known vendor relationships
    rels = db.query(VendorRelationship).all()
    rel_lookup = defaultdict(list)
    for r in rels:
        key = tuple(sorted([r.vendor_a_id, r.vendor_b_id]))
        rel_lookup[key].append(r)

    # 4. Construct Co-Bidding Graph
    now = datetime.now(timezone.utc)
    co_bids = defaultdict(lambda: {"count": 0, "weight": 0.0, "tenders": [], "timestamps": []})

    for tid, t_bids in bids_by_tender.items():
        v_ids = list({b.vendor_id for b in t_bids if b.vendor_id in vendor_map})
        if len(v_ids) < 2:
            continue

        t_obj = tender_map.get(tid)
        t_date = t_obj.published_date if t_obj and t_obj.published_date else now
        if t_date.tzinfo is None:
            t_date = t_date.replace(tzinfo=timezone.utc)

        days_ago = max(0.0, (now - t_date).total_seconds() / 86400.0)
        decay = math.exp(-LAMBDA_DECAY * days_ago) if time_decay else 1.0

        for i in range(len(v_ids)):
            for j in range(i + 1, len(v_ids)):
                pair = tuple(sorted([v_ids[i], v_ids[j]]))
                co_bids[pair]["count"] += 1
                co_bids[pair]["weight"] += decay
                co_bids[pair]["tenders"].append(tid)
                co_bids[pair]["timestamps"].append(t_date.timestamp())

    # Build NetworkX graph for Louvain clustering
    G = nx.Graph()
    for v_id in vendor_map:
        if vendor_bid_counts[v_id] > 0:
            G.add_node(v_id)

    links_list = []
    emerging_cartels = []

    for (v1, v2), data in co_bids.items():
        if data["count"] < min_co_bids:
            continue

        G.add_edge(v1, v2, weight=data["weight"])

        pair_rels = rel_lookup.get((v1, v2), [])
        has_shared_dir = any(r.relationship_type.value == "shared_director" if hasattr(r.relationship_type, "value") else r.relationship_type == "shared_director" for r in pair_rels)
        has_shared_addr = any(r.relationship_type.value == "shared_address" if hasattr(r.relationship_type, "value") else r.relationship_type == "shared_address" for r in pair_rels)
        has_shared_bank = any(r.relationship_type.value == "shared_bank_account" if hasattr(r.relationship_type, "value") else r.relationship_type == "shared_bank_account" for r in pair_rels)

        # Temporal Drift Analysis: calculate if co-bids accelerated in recent half
        timestamps = sorted(data["timestamps"])
        drift_score = 0.0
        if len(timestamps) >= 3:
            midpoint = len(timestamps) // 2
            early_interval = max(1.0, timestamps[midpoint] - timestamps[0])
            late_interval = max(1.0, timestamps[-1] - timestamps[midpoint])
            accel_ratio = early_interval / late_interval
            # High acceleration ratio = co-bidding frequency is intensifying recently
            drift_score = round(min(100.0, max(0.0, (accel_ratio - 1.0) * 35.0 + data["count"] * 5.0)), 2)

        link_record = {
            "source": v1,
            "target": v2,
            "co_bid_count": data["count"],
            "weight": round(data["weight"], 3),
            "shared_director": has_shared_dir,
            "shared_address": has_shared_addr,
            "shared_bank": has_shared_bank,
            "temporal_drift_score": drift_score,
            "is_collusive_flag": has_shared_dir or has_shared_addr or has_shared_bank or data["count"] >= 4,
        }
        links_list.append(link_record)

        if drift_score >= 45.0 or (data["count"] >= 3 and (has_shared_dir or has_shared_addr)):
            emerging_cartels.append({
                "vendor_a": {"id": v1, "name": vendor_map[v1].name},
                "vendor_b": {"id": v2, "name": vendor_map[v2].name},
                "co_bid_count": data["count"],
                "drift_score": drift_score,
                "shared_director": has_shared_dir,
                "shared_address": has_shared_addr,
                "risk_tier": "CRITICAL" if drift_score >= 70 or has_shared_dir else "HIGH",
                "recommended_action": "Disqualify co-bids on active RFP and subpoena corporate registry filing.",
            })

    # Louvain Community Detection
    community_map = {}
    if len(G.nodes) > 1 and len(G.edges) > 0:
        try:
            communities = list(nx.community.louvain_communities(G, weight="weight", seed=42))
            for c_id, comm in enumerate(communities):
                for node in comm:
                    community_map[node] = c_id
        except Exception as e:
            logger.warning("Louvain clustering error: %s", e)

    # Compile Node objects
    nodes_list = []
    for v_id, v in vendor_map.items():
        if vendor_bid_counts[v_id] == 0:
            continue

        bids_cnt = vendor_bid_counts[v_id]
        wins_cnt = vendor_win_counts[v_id]
        win_rate = round((wins_cnt / bids_cnt) * 100.0, 1) if bids_cnt > 0 else 0.0
        degree = G.degree(v_id) if v_id in G else 0

        # Estimate vendor risk from win concentration and network clustering
        est_risk = min(100.0, round(win_rate * 0.8 + degree * 4.0, 1))

        nodes_list.append({
            "id": v.id,
            "name": v.name,
            "reg_number": v.registration_number,
            "cluster_id": community_map.get(v.id, 0),
            "bids_count": bids_cnt,
            "wins_count": wins_cnt,
            "win_rate": win_rate,
            "degree": degree,
            "risk_score": est_risk,
            "risk_category": "critical" if est_risk >= 80 else "high" if est_risk >= 51 else "medium" if est_risk >= 26 else "low",
        })

    emerging_cartels.sort(key=lambda x: x["drift_score"], reverse=True)

    return {
        "nodes": nodes_list,
        "links": links_list,
        "emerging_cartels": emerging_cartels,
        "total_vendors": len(nodes_list),
        "total_edges": len(links_list),
        "total_communities": len(set(community_map.values())) if community_map else 0,
        "emergent_cartels_count": len(emerging_cartels),
    }
