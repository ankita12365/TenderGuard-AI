"""
Collusion Network, Bipartite Projection & Temporal Cartel Explorer — TenderGuard AI.

Implements:
  1. Vendor–Tender Bipartite Graph construction and Vendor Co-Bidding Projection.
  2. Real Jaccard similarity: J(A, B) = |T_A ∩ T_B| / |T_A ∪ T_B|.
  3. Time-decayed co-bidding edge weights: w(e_uv, t) = sum exp(-ln(2)/T_half * (t - t_k)).
  4. Louvain community modularity clustering and Degree Centrality.
  5. BFS & DFS neighborhood/path exploration for investigator drill-down.
  6. Observed (registry/corporate) vs Inferred (co-bidding projection) edge provenance,
     including relationship_type, evidence_source, confidence, and observation dates.
"""
from __future__ import annotations

import logging
import math
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Optional

import networkx as nx
from sqlalchemy.orm import Session

from app.models.bid import Bid
from app.models.tender import Tender
from app.models.vendor import Vendor
from app.models.vendor_relationship import VendorRelationship

logger = logging.getLogger(__name__)

HALF_LIFE_DAYS = 180.0
LAMBDA_DECAY = math.log(2) / HALF_LIFE_DAYS


def _rel_type_str(rel: VendorRelationship) -> str:
    return rel.relationship_type.value if hasattr(rel.relationship_type, "value") else str(rel.relationship_type)


def get_tender_emergence_score(
    bidder_ids: list[int],
    department: Optional[str],
    db: Session,
    max_date: Optional[datetime] = None,
) -> tuple[float, dict[str, Any]]:
    """
    Compute a 0–100 temporal co-bidding acceleration (`collusion_emergence`) score
    for the bidders participating in a tender, using historical co-bids up to `max_date`.
    """
    unique_bidders = sorted({int(v) for v in bidder_ids if v is not None})
    if len(unique_bidders) < 2:
        return 0.0, {
            "available": False,
            "reason": "Requires at least 2 distinct bidders to evaluate co-bid emergence.",
            "pairs_evaluated": 0,
            "max_drift_score": 0.0,
        }

    q = (
        db.query(Bid.tender_id, Bid.vendor_id, Tender.published_date)
        .join(Tender, Tender.id == Bid.tender_id)
        .filter(Bid.vendor_id.in_(unique_bidders))
    )
    if department:
        q = q.filter(Tender.department == department)
    if max_date is not None:
        q = q.filter((Tender.published_date.is_(None)) | (Tender.published_date <= max_date))

    rows = q.all()
    tenders_bidders: dict[int, tuple[set[int], Optional[datetime]]] = {}
    for tid, vid, pub_dt in rows:
        if tid not in tenders_bidders:
            tenders_bidders[tid] = (set(), pub_dt)
        tenders_bidders[tid][0].add(vid)

    now = datetime.now(timezone.utc)
    pair_timestamps: dict[tuple[int, int], list[float]] = defaultdict(list)

    for tid, (vset, pub_dt) in tenders_bidders.items():
        if len(vset) < 2:
            continue
        dt = pub_dt or now
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        ts = dt.timestamp()
        vlist = sorted(vset)
        for i in range(len(vlist)):
            for j in range(i + 1, len(vlist)):
                pair_timestamps[(vlist[i], vlist[j])].append(ts)

    if not pair_timestamps:
        return 0.0, {
            "available": True,
            "reason": "No prior shared tender co-bidding history among current bidders.",
            "pairs_evaluated": 0,
            "max_drift_score": 0.0,
        }

    best_drift = 0.0
    best_pair: Optional[tuple[int, int]] = None
    for pair, ts_list in pair_timestamps.items():
        ts_sorted = sorted(ts_list)
        count = len(ts_sorted)
        if count >= 3:
            mid = count // 2
            early_interval = max(86400.0, ts_sorted[mid] - ts_sorted[0])
            late_interval = max(86400.0, ts_sorted[-1] - ts_sorted[mid])
            accel_ratio = early_interval / late_interval
            drift = round(min(100.0, max(0.0, (accel_ratio - 1.0) * 35.0 + count * 5.0)), 2)
        elif count == 2:
            drift = 15.0
        else:
            drift = 0.0
        if drift > best_drift:
            best_drift = drift
            best_pair = pair

    return best_drift, {
        "available": True,
        "pairs_evaluated": len(pair_timestamps),
        "max_drift_score": best_drift,
        "top_pair_vendor_ids": list(best_pair) if best_pair else [],
    }


def build_collusion_network(
    db: Session,
    department: Optional[str] = None,
    min_co_bids: int = 1,
    time_decay: bool = True,
) -> dict[str, Any]:
    """
    Construct the vendor–tender bipartite graph, project it onto a vendor–vendor
    co-bidding network, merge observed corporate relationships, and compute:
      - Jaccard similarity per edge
      - Degree centrality & Louvain communities
      - Temporal acceleration / drift score
      - Observed vs Inferred edge provenance
    """
    vendors = db.query(Vendor).all()
    vendor_map = {v.id: v for v in vendors}

    t_query = db.query(Tender)
    if department and department != "all":
        t_query = t_query.filter(Tender.department == department)
    tenders = t_query.all()
    tender_map = {t.id: t for t in tenders}
    tender_ids = list(tender_map.keys())

    if not tender_ids:
        return {
            "nodes": [],
            "links": [],
            "emerging_cartels": [],
            "total_vendors": 0,
            "total_edges": 0,
            "total_communities": 0,
            "emergent_cartels_count": 0,
            "bipartite_stats": {
                "vendor_nodes": 0,
                "tender_nodes": 0,
                "bipartite_edges": 0,
                "observed_edges": 0,
                "inferred_edges": 0,
            },
            "departments": [],
        }

    all_depts = sorted({t.department for t in db.query(Tender.department).distinct().all() if t[0]})

    bids = db.query(Bid).filter(Bid.tender_id.in_(tender_ids)).all()
    bids_by_tender: dict[int, list[Bid]] = defaultdict(list)
    vendor_tenders: dict[int, set[int]] = defaultdict(set)
    vendor_bid_counts: dict[int, int] = defaultdict(int)
    vendor_win_counts: dict[int, int] = defaultdict(int)

    for b in bids:
        if b.vendor_id not in vendor_map:
            continue
        bids_by_tender[b.tender_id].append(b)
        vendor_tenders[b.vendor_id].add(b.tender_id)
        vendor_bid_counts[b.vendor_id] += 1
        if b.is_winner:
            vendor_win_counts[b.vendor_id] += 1

    # Observed corporate/registry relationships
    rels = db.query(VendorRelationship).all()
    rel_lookup: dict[tuple[int, int], list[VendorRelationship]] = defaultdict(list)
    for r in rels:
        key = tuple(sorted([r.vendor_a_id, r.vendor_b_id]))
        rel_lookup[key].append(r)

    # Bipartite co-bidding projection
    now = datetime.now(timezone.utc)
    co_bids: dict[tuple[int, int], dict[str, Any]] = defaultdict(
        lambda: {"count": 0, "weight": 0.0, "tenders": [], "timestamps": [], "dates": []}
    )

    for tid, t_bids in bids_by_tender.items():
        v_ids = sorted({b.vendor_id for b in t_bids})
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
                pair = (v_ids[i], v_ids[j])
                co_bids[pair]["count"] += 1
                co_bids[pair]["weight"] += decay
                co_bids[pair]["tenders"].append(tid)
                co_bids[pair]["timestamps"].append(t_date.timestamp())
                co_bids[pair]["dates"].append(t_date.date().isoformat())

    G = nx.Graph()
    for v_id in vendor_map:
        if vendor_bid_counts[v_id] > 0:
            G.add_node(v_id)

    links_list = []
    emerging_cartels = []
    observed_edges = 0
    inferred_edges = 0

    all_pairs = set(co_bids.keys()) | {
        pair for pair in rel_lookup.keys()
        if pair[0] in vendor_map and pair[1] in vendor_map and (vendor_bid_counts[pair[0]] > 0 or vendor_bid_counts[pair[1]] > 0)
    }

    for pair in sorted(all_pairs):
        v1, v2 = pair
        data = co_bids.get(pair, {"count": 0, "weight": 0.0, "tenders": [], "timestamps": [], "dates": []})
        pair_rels = rel_lookup.get(pair, [])

        # Include edge if co-bids meet threshold OR an observed corporate relationship exists
        if data["count"] < min_co_bids and not pair_rels:
            continue

        G.add_node(v1)
        G.add_node(v2)

        rel_types = [_rel_type_str(r) for r in pair_rels]
        has_shared_dir = "shared_director" in rel_types
        has_shared_addr = "shared_address" in rel_types
        has_shared_bank = "shared_bank_account" in rel_types

        # True Jaccard similarity from bipartite tender sets
        t_a = vendor_tenders.get(v1, set())
        t_b = vendor_tenders.get(v2, set())
        union_size = len(t_a | t_b)
        jaccard = round(len(t_a & t_b) / union_size, 4) if union_size > 0 else 0.0

        # Temporal acceleration / drift score (clamped to day-level minimum interval)
        timestamps = sorted(data["timestamps"])
        drift_score = 0.0
        if len(timestamps) >= 3:
            midpoint = len(timestamps) // 2
            early_interval = max(86400.0, timestamps[midpoint] - timestamps[0])
            late_interval = max(86400.0, timestamps[-1] - timestamps[midpoint])
            accel_ratio = early_interval / late_interval
            drift_score = round(min(100.0, max(0.0, (accel_ratio - 1.0) * 35.0 + data["count"] * 5.0)), 2)

        # Edge provenance: observed vs inferred
        if pair_rels:
            evidence_source = "observed"
            observed_edges += 1
            primary_rel_type = rel_types[0]
            confidence = round(max(float(r.confidence_score or 0.0) for r in pair_rels), 3)
            obs_dates = [
                d.isoformat()
                for r in pair_rels
                for d in (r.first_observed, r.last_observed)
                if d is not None
            ]
            observation_date = max(obs_dates) if obs_dates else (max(data["dates"]) if data["dates"] else None)
        else:
            evidence_source = "inferred"
            inferred_edges += 1
            primary_rel_type = "co_bidding_projection"
            confidence = round(min(1.0, 0.35 + 0.45 * jaccard + 0.05 * min(data["count"], 4)), 3)
            observation_date = max(data["dates"]) if data["dates"] else None

        edge_weight = round(data["weight"] if data["weight"] > 0 else confidence, 3)
        G.add_edge(v1, v2, weight=edge_weight)

        link_record = {
            "source": v1,
            "target": v2,
            "co_bid_count": data["count"],
            "weight": edge_weight,
            "jaccard_similarity": jaccard,
            "shared_director": has_shared_dir,
            "shared_address": has_shared_addr,
            "shared_bank": has_shared_bank,
            "temporal_drift_score": drift_score,
            "is_collusive_flag": has_shared_dir or has_shared_addr or has_shared_bank or data["count"] >= 4,
            "relationship_type": primary_rel_type,
            "evidence_source": evidence_source,
            "confidence": confidence,
            "observation_date": observation_date,
            "shared_tender_ids": data["tenders"][:20],
        }
        links_list.append(link_record)

        if drift_score >= 45.0 or (data["count"] >= 3 and (has_shared_dir or has_shared_addr)):
            emerging_cartels.append({
                "vendor_a": {"id": v1, "name": vendor_map[v1].name},
                "vendor_b": {"id": v2, "name": vendor_map[v2].name},
                "co_bid_count": data["count"],
                "drift_score": drift_score,
                "jaccard_similarity": jaccard,
                "shared_director": has_shared_dir,
                "shared_address": has_shared_addr,
                "evidence_source": evidence_source,
                "risk_tier": "CRITICAL" if drift_score >= 70 or has_shared_dir else "HIGH",
                "recommended_action": "Review shared tender documentation and verify beneficial ownership disclosures.",
            })

    # Louvain Community Detection & Degree Centrality
    community_map: dict[int, int] = {}
    centrality_map: dict[int, float] = {}
    if len(G.nodes) > 1 and len(G.edges) > 0:
        try:
            communities = list(nx.community.louvain_communities(G, weight="weight", seed=42))
            for c_id, comm in enumerate(communities):
                for node in comm:
                    community_map[node] = c_id
        except Exception as e:
            logger.warning("Louvain clustering error: %s", e)
        centrality_map = nx.degree_centrality(G)

    nodes_list = []
    for v_id in sorted(G.nodes):
        v = vendor_map.get(v_id)
        if not v:
            continue
        bids_cnt = vendor_bid_counts[v_id]
        wins_cnt = vendor_win_counts[v_id]
        win_rate = round((wins_cnt / bids_cnt) * 100.0, 1) if bids_cnt > 0 else 0.0
        degree = G.degree(v_id)
        deg_centrality = round(float(centrality_map.get(v_id, 0.0)), 4)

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
            "degree_centrality": deg_centrality,
            "risk_score": est_risk,
            "risk_category": "critical" if est_risk >= 76 else "high" if est_risk >= 51 else "medium" if est_risk >= 26 else "low",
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
        "bipartite_stats": {
            "vendor_nodes": len(nodes_list),
            "tender_nodes": len({tid for tids in vendor_tenders.values() for tid in tids}),
            "bipartite_edges": sum(len(tids) for tids in vendor_tenders.values()),
            "observed_edges": observed_edges,
            "inferred_edges": inferred_edges,
        },
        "departments": all_depts,
    }


def explore_collusion_subgraph(
    db: Session,
    start_vendor_id: int,
    mode: str = "bfs",
    max_depth: int = 3,
    department: Optional[str] = None,
) -> dict[str, Any]:
    """
    Explore vendor neighborhood using Breadth-First Search (BFS) or
    Depth-First Search (DFS) up to `max_depth` hops.
    """
    net = build_collusion_network(db, department=department, min_co_bids=1, time_decay=True)
    node_lookup = {n["id"]: n for n in net["nodes"]}
    if start_vendor_id not in node_lookup:
        return {
            "start_vendor_id": start_vendor_id,
            "mode": mode,
            "max_depth": max_depth,
            "traversal_order": [],
            "layers": {},
            "edges": [],
        }

    adj: dict[int, list[int]] = defaultdict(list)
    edge_map: dict[tuple[int, int], dict[str, Any]] = {}
    for lnk in net["links"]:
        u, v = lnk["source"], lnk["target"]
        adj[u].append(v)
        adj[v].append(u)
        edge_map[(min(u, v), max(u, v))] = lnk

    for k in adj:
        adj[k].sort()

    visited: dict[int, int] = {start_vendor_id: 0}
    order: list[dict[str, Any]] = []
    traversed_edges: list[dict[str, Any]] = []

    if mode.lower() == "dfs":
        stack: list[tuple[int, int, Optional[int]]] = [(start_vendor_id, 0, None)]
        seen: set[int] = set()
        while stack:
            curr, depth, parent = stack.pop()
            if curr in seen or depth > max_depth:
                continue
            seen.add(curr)
            visited[curr] = depth
            order.append({"vendor_id": curr, "name": node_lookup[curr]["name"], "depth": depth, "parent_id": parent})
            if parent is not None:
                ek = (min(parent, curr), max(parent, curr))
                if ek in edge_map:
                    traversed_edges.append(edge_map[ek])
            if depth < max_depth:
                for nxt in reversed(adj[curr]):
                    if nxt not in seen:
                        stack.append((nxt, depth + 1, curr))
    else:
        q: deque[tuple[int, int, Optional[int]]] = deque([(start_vendor_id, 0, None)])
        while q:
            curr, depth, parent = q.popleft()
            order.append({"vendor_id": curr, "name": node_lookup[curr]["name"], "depth": depth, "parent_id": parent})
            if parent is not None:
                ek = (min(parent, curr), max(parent, curr))
                if ek in edge_map:
                    traversed_edges.append(edge_map[ek])
            if depth < max_depth:
                for nxt in adj[curr]:
                    if nxt not in visited:
                        visited[nxt] = depth + 1
                        q.append((nxt, depth + 1, curr))

    layers: dict[int, list[int]] = defaultdict(list)
    for vid, d in visited.items():
        layers[d].append(vid)

    return {
        "start_vendor_id": start_vendor_id,
        "mode": mode.lower(),
        "max_depth": max_depth,
        "traversal_order": order,
        "layers": {str(k): v for k, v in sorted(layers.items())},
        "edges": traversed_edges,
    }


def build_collusion_timeline(
    db: Session,
    department: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    vendor_ids: Optional[list[int]] = None,
) -> dict[str, Any]:
    """
    Build a chronological Vendor Group Investigation Timeline combining:
      - Tender participation & award sequences
      - Corporate relationship formation dates (`first_observed`, `last_observed`)
      - Repeating cycle detection & statistical permutation p-value
    """
    from app.services.ml import rotation_detector

    vendor_map = {v.id: v for v in db.query(Vendor).all()}
    q_tenders = db.query(Tender).order_by(Tender.published_date.asc().nullslast(), Tender.id.asc())
    if department and department != "ALL":
        q_tenders = q_tenders.filter(Tender.department == department)
    if start_date is not None:
        q_tenders = q_tenders.filter(Tender.published_date >= start_date)
    if end_date is not None:
        q_tenders = q_tenders.filter(Tender.published_date <= end_date)
    tenders = q_tenders.all()

    t_ids = [t.id for t in tenders]
    bids_by_t: dict[int, list[Bid]] = defaultdict(list)
    if t_ids:
        for b in db.query(Bid).filter(Bid.tender_id.in_(t_ids)).all():
            bids_by_t[b.tender_id].append(b)

    v_filter = set(vendor_ids) if vendor_ids else None
    timeline_events: list[dict[str, Any]] = []
    win_history_seq: list[dict[str, Any]] = []
    winner_labels: list[str] = []
    participating_vendors: set[int] = set()

    for t in tenders:
        tb = bids_by_t.get(t.id, [])
        t_vids = [b.vendor_id for b in tb]
        if v_filter and not (set(t_vids) & v_filter):
            continue
        for vid in t_vids:
            participating_vendors.add(vid)
        win_b = next((b for b in tb if b.is_winner), None)
        win_id = win_b.vendor_id if win_b else None
        win_name = vendor_map[win_id].name if (win_id and win_id in vendor_map) else None
        dt_obj = t.deadline or t.published_date or t.created_at
        dt_str = dt_obj.date().isoformat() if dt_obj else "Unknown"

        if win_id:
            win_history_seq.append({"tender_id": t.id, "winning_vendor_id": win_id})
            winner_labels.append(win_name or f"Vendor #{win_id}")

        rs = round(float(t.risk_score * 100.0 if (t.risk_score or 0) <= 1.0 else (t.risk_score or 0)), 1) if t.risk_score is not None else None
        timeline_events.append({
            "event_type": "tender_award" if win_id else "tender_bidding",
            "date": dt_str,
            "tender_id": t.id,
            "title": t.title,
            "department": t.department,
            "winner_vendor_id": win_id,
            "winner_name": win_name,
            "bidder_count": len(tb),
            "bidders": [
                {"vendor_id": b.vendor_id, "name": vendor_map[b.vendor_id].name if b.vendor_id in vendor_map else f"Vendor #{b.vendor_id}", "bid_amount": b.bid_amount, "is_winner": b.is_winner}
                for b in tb
            ],
            "risk_score": rs,
        })

    # Include corporate relationship formation events for participating vendors
    rel_q = db.query(VendorRelationship).all()
    for r in rel_q:
        target_set = v_filter if v_filter else participating_vendors
        if target_set and not ({r.vendor_a_id, r.vendor_b_id} & target_set):
            continue
        va_name = vendor_map[r.vendor_a_id].name if r.vendor_a_id in vendor_map else f"Vendor #{r.vendor_a_id}"
        vb_name = vendor_map[r.vendor_b_id].name if r.vendor_b_id in vendor_map else f"Vendor #{r.vendor_b_id}"
        form_dt = r.first_observed or r.last_observed
        timeline_events.append({
            "event_type": "relationship_observed",
            "date": form_dt.isoformat() if form_dt else (r.created_at.date().isoformat() if r.created_at else "Unknown"),
            "relationship_id": r.id,
            "relationship_type": _rel_type_str(r),
            "confidence_score": r.confidence_score,
            "vendor_a_id": r.vendor_a_id,
            "vendor_a_name": va_name,
            "vendor_b_id": r.vendor_b_id,
            "vendor_b_name": vb_name,
            "title": f"{_rel_type_str(r).replace('_', ' ').title()}: {va_name} ↔ {vb_name}",
        })

    timeline_events.sort(key=lambda e: e.get("date") or "9999-99-99")

    # Run cycle + significance test across the filtered sequence (newest-first slice for BidRotationDetector)
    rot_score, rot_detail = rotation_detector.score(
        win_history_seq[-1]["winning_vendor_id"] if win_history_seq else None,
        list(reversed(win_history_seq[:-1])) if len(win_history_seq) > 1 else [],
        window_size=30,
    )

    return {
        "department": department or "ALL",
        "participating_vendors_count": len(participating_vendors),
        "awarded_tenders_count": len(win_history_seq),
        "observed_winner_sequence": winner_labels[-15:],
        "rotation_score": rot_score,
        "rotation_analysis": rot_detail,
        "pattern_label": (
            f"Cyclical bid rotation (period={rot_detail.get('period')}, p={rot_detail.get('p_value')})"
            if rot_detail.get("detected")
            else "No statistically significant cyclical rotation pattern detected"
        ),
        "disclaimer": "A recurring pattern is an investigative signal, not conclusive proof of collusion.",
        "events": timeline_events[-100:],
    }
