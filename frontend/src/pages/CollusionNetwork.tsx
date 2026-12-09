import { useState, useEffect, useMemo, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Share2, ShieldAlert, AlertTriangle, Users, Filter,
  Clock, RefreshCw, Eye, Sparkles, Building2, Link2, ExternalLink
} from "lucide-react";
import { fetchCollusionGraph, exploreCollusionSubgraph, fetchCollusionTimeline } from "@/services/api";
import type { CollusionNetworkResponse, CollusionNode, CollusionLink, CollusionExploreResponse, EmergingCartel } from "@/types";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";
import RiskBadge from "@/components/RiskBadge";
import EdgeDetailsModal from "@/components/EdgeDetailsModal";
import { Link } from "react-router-dom";

const CLUSTER_COLORS = [
  "#6366f1", "#ec4899", "#10b981", "#f59e0b",
  "#8b5cf6", "#06b6d4", "#f43f5e", "#14b8a6"
];

export default function CollusionNetwork() {
  const [data, setData] = useState<CollusionNetworkResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedDept, setSelectedDept] = useState<string>("all");
  const [minCoBids, setMinCoBids] = useState<number>(1);
  const [timeDecay, setTimeDecay] = useState<boolean>(true);
  const [selectedNode, setSelectedNode] = useState<CollusionNode | null>(null);
  const [selectedCartel, setSelectedCartel] = useState<EmergingCartel | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedEdge, setSelectedEdge] = useState<{ link: CollusionLink; source: CollusionNode; target: CollusionNode } | null>(null);
  const [exploreMode, setExploreMode] = useState<"bfs" | "dfs">("bfs");
  const [exploreResult, setExploreResult] = useState<CollusionExploreResponse | null>(null);
  const [timeline, setTimeline] = useState<any | null>(null);
  const [tlStart, setTlStart] = useState("");
  const [tlEnd, setTlEnd] = useState("");
  const [evidenceFilter, setEvidenceFilter] = useState<string>("all");
  const [minConfidence, setMinConfidence] = useState<number>(0);
  const [playbackIdx, setPlaybackIdx] = useState<number>(-1);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);

  const playbackDates = useMemo(() => {
    const dates = new Set<string>();
    (data?.links || []).forEach((l) => {
      if (l.observation_date) dates.add(l.observation_date.slice(0, 10));
    });
    (timeline?.events || []).forEach((e: any) => {
      if (e.date) dates.add(String(e.date).slice(0, 10));
    });
    return Array.from(dates).sort();
  }, [data, timeline]);

  const activePlaybackDate =
    playbackIdx >= 0 && playbackIdx < playbackDates.length ? playbackDates[playbackIdx] : null;

  useEffect(() => {
    if (!isPlaying || playbackDates.length === 0) return;
    const t = setInterval(() => {
      setPlaybackIdx((prev) => {
        if (prev + 1 >= playbackDates.length) {
          setIsPlaying(false);
          return playbackDates.length - 1;
        }
        return prev + 1;
      });
    }, 900);
    return () => clearInterval(t);
  }, [isPlaying, playbackDates.length]);

  const visibleLinks = useMemo(() => {
    return (data?.links || []).filter((l) => {
      if (evidenceFilter === "shared_director" && !l.shared_director) return false;
      if (evidenceFilter === "shared_address" && !l.shared_address) return false;
      if (evidenceFilter === "shared_bank" && !l.shared_bank) return false;
      if (evidenceFilter === "collusive" && !l.is_collusive_flag) return false;
      if (minConfidence > 0 && (l.confidence ?? 0) < minConfidence) return false;
      if (activePlaybackDate && l.observation_date && l.observation_date.slice(0, 10) > activePlaybackDate) {
        return false;
      }
      return true;
    });
  }, [data, evidenceFilter, minConfidence, activePlaybackDate]);

  const runExplore = async (mode: "bfs" | "dfs") => {
    if (!selectedNode) return;
    setExploreMode(mode);
    try {
      const res = await exploreCollusionSubgraph(
        selectedNode.id,
        mode,
        3,
        selectedDept === "all" ? undefined : selectedDept
      );
      setExploreResult(res);
    } catch {
      setExploreResult(null);
    }
  };

  const svgRef = useRef<SVGSVGElement | null>(null);

  const loadGraph = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await fetchCollusionGraph(
        selectedDept === "all" ? undefined : selectedDept,
        minCoBids,
        timeDecay
      );
      setData(res);
      if (res.nodes.length > 0 && !selectedNode) {
        setSelectedNode(res.nodes[0]);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load collusion network");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGraph();
  }, [selectedDept, minCoBids, timeDecay]);

  useEffect(() => {
    fetchCollusionTimeline({
      department: selectedDept === "all" ? undefined : selectedDept,
      start_date: tlStart || undefined,
      end_date: tlEnd || undefined,
    }).then(setTimeline).catch(() => setTimeline(null));
  }, [selectedDept, tlStart, tlEnd]);

  // Compute 2D layout coordinates for nodes
  const layoutNodes = useMemo(() => {
    if (!data || !data.nodes.length) return [];
    const width = 800;
    const height = 550;
    const cx = width / 2;
    const cy = height / 2;
    const count = data.nodes.length;

    // Cluster by community
    const clusterCenters: Record<number, { x: number; y: number }> = {};
    const numClusters = data.total_communities || 4;
    for (let c = 0; c < numClusters; c++) {
      const angle = (c / numClusters) * 2 * Math.PI;
      const radius = 170;
      clusterCenters[c] = {
        x: cx + radius * Math.cos(angle),
        y: cy + radius * Math.sin(angle),
      };
    }

    return data.nodes.map((node, i) => {
      const center = clusterCenters[node.cluster_id] || { x: cx, y: cy };
      const jitterAngle = (i * 1.37) % (2 * Math.PI);
      const jitterDist = 35 + ((i * 29) % 75);
      return {
        ...node,
        x: Math.max(40, Math.min(width - 40, center.x + jitterDist * Math.cos(jitterAngle))),
        y: Math.max(40, Math.min(height - 40, center.y + jitterDist * Math.sin(jitterAngle))),
      };
    });
  }, [data]);

  const nodeMap = useMemo(() => {
    const map = new Map<number, typeof layoutNodes[0]>();
    layoutNodes.forEach(n => map.set(n.id, n));
    return map;
  }, [layoutNodes]);

  // Filtered nodes based on search
  const filteredNodes = useMemo(() => {
    if (!searchQuery.trim()) return layoutNodes;
    const q = searchQuery.toLowerCase();
    return layoutNodes.filter(n => n.name.toLowerCase().includes(q) || n.reg_number.toLowerCase().includes(q));
  }, [layoutNodes, searchQuery]);

  // Selected node connected links and co-bidders
  const connectedLinks = useMemo(() => {
    if (!selectedNode || !data) return [];
    return data.links.filter(l => l.source === selectedNode.id || l.target === selectedNode.id);
  }, [selectedNode, data]);

  const connectedVendors = useMemo(() => {
    if (!selectedNode || !data) return [];
    return connectedLinks.map(link => {
      const otherId = link.source === selectedNode.id ? link.target : link.source;
      const otherNode = data.nodes.find(n => n.id === otherId);
      return {
        vendor: otherNode,
        link,
      };
    }).filter(item => item.vendor !== undefined);
  }, [selectedNode, connectedLinks, data]);

  const handleRunDemo = () => {
    setMinCoBids(1);
    setTimeDecay(true);
    if (data?.nodes && data.nodes.length > 0) {
      const topNode = data.nodes.find(n => n.risk_category === "critical" || n.risk_category === "high") || data.nodes[0];
      setSelectedNode(topNode);
      if (data.emerging_cartels && data.emerging_cartels.length > 0) {
        setSelectedCartel(data.emerging_cartels[0]);
      }
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-surface-200 dark:border-navy-800">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
              Cartel Analysis
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-pink-500/10 text-pink-500 border border-pink-500/20 flex items-center gap-1">
              <Sparkles size={12} /> Temporal Drift AI
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-surface-900 dark:text-white mt-1">
            Collusion Network &amp; Cartel Drift Explorer
          </h1>
          <p className="text-sm text-surface-500 dark:text-navy-400 mt-0.5">
            Dynamic time-decayed co-bidding bipartite projection with Louvain community isolation and quarterly embedding drift detection.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={loadGraph}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-surface-100 hover:bg-surface-200 dark:bg-navy-800 dark:hover:bg-navy-700 text-surface-700 dark:text-navy-200 transition-colors shadow-sm"
          >
            <RefreshCw size={14} className={loading ? "animate-spin text-indigo-500" : ""} />
            Refresh Network
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {/* Control Bar */}
      <div className="bg-surface-100/70 dark:bg-navy-900/60 backdrop-blur-md p-4 rounded-2xl border border-surface-200 dark:border-navy-800 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          {/* Department Selector */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold text-surface-700 dark:text-navy-300">Department:</span>
            <select
              value={selectedDept}
              onChange={e => setSelectedDept(e.target.value)}
              className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
            >
              <option value="all">All Departments (Cross-Ministry Network)</option>
              {(data?.departments || []).map(dept => (
                <option key={dept} value={dept}>{dept}</option>
              ))}
            </select>
            {selectedNode && (
              <div className="flex items-center gap-1 ml-2">
                <button
                  onClick={() => runExplore("bfs")}
                  className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-indigo-500/10 text-indigo-500 border border-indigo-500/20 hover:bg-indigo-500/20"
                >
                  BFS Neighborhood
                </button>
                <button
                  onClick={() => runExplore("dfs")}
                  className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-violet-500/10 text-violet-500 border border-violet-500/20 hover:bg-violet-500/20"
                >
                  DFS Path
                </button>
              </div>
            )}
          </div>

          {/* Vendor Focus Dropdown */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold text-surface-700 dark:text-navy-300">Select Vendor:</span>
            <select
              value={selectedNode?.id || ""}
              onChange={e => {
                const nid = Number(e.target.value);
                const found = layoutNodes.find(n => n.id === nid);
                if (found) setSelectedNode(found);
              }}
              className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold max-w-xs"
            >
              <option value="">-- Choose Vendor to Inspect Cartel Ring --</option>
              {layoutNodes.map(n => (
                <option key={n.id} value={n.id}>
                  {n.name} (#{n.id}) - Cluster #{n.cluster_id} ({n.degree} ties)
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 pt-2 border-t border-surface-200/60 dark:border-navy-800/60">
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex items-center gap-2">
              <Filter size={15} className="text-surface-400 dark:text-navy-500" />
              <span className="text-xs font-medium text-surface-600 dark:text-navy-300">Min Co-Bids:</span>
              <input
                type="range"
                min="1"
                max="5"
                step="1"
                value={minCoBids}
                onChange={e => setMinCoBids(Number(e.target.value))}
                className="w-24 accent-indigo-500 cursor-pointer"
              />
              <span className="text-xs font-bold px-2 py-0.5 rounded bg-surface-200 dark:bg-navy-800 text-surface-800 dark:text-navy-200">
                {minCoBids}
              </span>
            </div>

            <div className="h-4 w-px bg-surface-300 dark:bg-navy-700" />

            <label className="flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={timeDecay}
                onChange={e => setTimeDecay(e.target.checked)}
                className="rounded text-indigo-600 focus:ring-indigo-500 accent-indigo-500"
              />
              <span className="text-xs font-medium text-surface-700 dark:text-navy-300 flex items-center gap-1">
                <Clock size={13} className="text-indigo-400" />
                Exponential Time Decay (180d Half-Life)
              </span>
            </label>
          </div>

          <div className="flex items-center gap-3">
            <input
              type="text"
              placeholder="Search vendor in graph..."
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-800 dark:text-navy-200 placeholder-surface-400 dark:placeholder-navy-600 focus:outline-none focus:ring-1 focus:ring-indigo-500 w-52"
            />
          </div>
        </div>

        {/* Evidence Filters & Temporal Graph Playback */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-surface-200/60 dark:border-navy-800/60 text-xs">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="font-semibold text-surface-600 dark:text-navy-300 mr-1">Evidence Filter:</span>
            {[
              { id: "all", label: "All Edges" },
              { id: "shared_director", label: "Shared Director" },
              { id: "shared_address", label: "Shared Address" },
              { id: "shared_bank", label: "Shared Bank" },
              { id: "collusive", label: "Collusive Flag" },
            ].map((ef) => (
              <button
                key={ef.id}
                onClick={() => setEvidenceFilter(ef.id)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors ${
                  evidenceFilter === ef.id
                    ? "bg-indigo-600 text-white border-indigo-600"
                    : "bg-white dark:bg-navy-950 text-surface-600 dark:text-navy-300 border-surface-200 dark:border-navy-700"
                }`}
              >
                {ef.label}
              </button>
            ))}
            <span className="ml-2 text-[11px] text-surface-500">Min Conf:</span>
            <input
              type="range"
              min="0"
              max="0.9"
              step="0.1"
              value={minConfidence}
              onChange={(e) => setMinConfidence(Number(e.target.value))}
              className="w-16 accent-indigo-500"
            />
            <span className="font-mono text-[11px]">{Math.round(minConfidence * 100)}%</span>
          </div>

          {playbackDates.length > 0 && (
            <div className="flex items-center gap-2">
              <button
                onClick={() => {
                  if (playbackIdx < 0 || playbackIdx >= playbackDates.length - 1) setPlaybackIdx(0);
                  setIsPlaying((p) => !p);
                }}
                className="px-2.5 py-1 rounded-lg bg-pink-500/15 text-pink-500 border border-pink-500/30 font-semibold text-[11px]"
              >
                {isPlaying ? "Pause Playback" : "Temporal Playback"}
              </button>
              <input
                type="range"
                min={-1}
                max={playbackDates.length - 1}
                value={playbackIdx}
                onChange={(e) => { setIsPlaying(false); setPlaybackIdx(Number(e.target.value)); }}
                className="w-24 accent-pink-500"
              />
              <span className="font-mono text-[11px] text-surface-600 dark:text-navy-300">
                {activePlaybackDate || "Full Timeline"}
              </span>
            </div>
          )}
        </div>
      </div>

      {loading ? (
        <LoadingSpinner message="Calculating time-decayed graph and Louvain clusters..." />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Network Graph Canvas */}
          <div className="lg:col-span-2 bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-4 relative overflow-hidden flex flex-col shadow-card">
            <div className="flex items-center justify-between pb-3 mb-2 border-b border-surface-200 dark:border-navy-800">
              <div className="flex items-center gap-2">
                <Share2 size={16} className="text-indigo-500" />
                <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                  Co-Bidding Bipartite Topology &amp; Cartel Clusters
                </h3>
              </div>
              <div className="flex items-center gap-3 text-xs text-surface-500 dark:text-navy-400">
                <span>{data?.total_vendors || 0} Vendors</span>
                <span>•</span>
                <span>{data?.total_edges || 0} Co-Bid Edges</span>
                <span>•</span>
                <span className="text-pink-500 font-semibold">{data?.emergent_cartels_count || 0} Emergent Rings</span>
              </div>
            </div>

            {/* SVG Visualizer */}
            <div className="flex-1 w-full h-[520px] bg-slate-950/90 rounded-xl relative overflow-hidden border border-navy-800">
              <svg ref={svgRef} className="w-full h-full select-none" viewBox="0 0 800 550">
                <defs>
                  <radialGradient id="node-glow" cx="50%" cy="50%" r="50%">
                    <stop offset="0%" stopColor="#818cf8" stopOpacity="0.4" />
                    <stop offset="100%" stopColor="#818cf8" stopOpacity="0" />
                  </radialGradient>
                </defs>

                {/* Edges */}
                {visibleLinks.map((link, idx) => {
                  const s = nodeMap.get(link.source);
                  const t = nodeMap.get(link.target);
                  if (!s || !t) return null;

                  const isSelected = selectedNode && (selectedNode.id === s.id || selectedNode.id === t.id);
                  const isCollusive = link.is_collusive_flag;
                  const isEmerging = link.temporal_drift_score >= 45.0;

                  return (
                    <line
                      key={`link-${idx}`}
                      x1={s.x}
                      y1={s.y}
                      x2={t.x}
                      y2={t.y}
                      stroke={
                        isEmerging
                          ? "#ec4899"
                          : isCollusive
                          ? "#ef4444"
                          : isSelected
                          ? "#6366f1"
                          : "#334155"
                      }
                      strokeWidth={isEmerging ? 3 : isCollusive ? 2.5 : isSelected ? 2 : Math.max(1, link.weight * 1.5)}
                      strokeDasharray={link.shared_director || link.shared_address ? "4 3" : undefined}
                      strokeOpacity={isSelected ? 1.0 : isEmerging || isCollusive ? 0.85 : 0.35}
                      className="cursor-pointer hover:stroke-indigo-400 transition-all"
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedEdge({ link, source: s, target: t });
                      }}
                      style={{ pointerEvents: 'stroke' }}
                    />
                  );
                })}

                {/* Nodes */}
                {filteredNodes.map(node => {
                  const isSelected = selectedNode?.id === node.id;
                  const clusterColor = CLUSTER_COLORS[node.cluster_id % CLUSTER_COLORS.length];
                  const r = Math.max(7, Math.min(18, 6 + node.degree * 1.5));

                  return (
                    <g
                      key={`node-${node.id}`}
                      className="cursor-pointer transition-transform duration-200"
                      onClick={() => setSelectedNode(node)}
                    >
                      {isSelected && (
                        <circle cx={node.x} cy={node.y} r={r + 10} fill="url(#node-glow)" />
                      )}
                      <circle
                        cx={node.x}
                        cy={node.y}
                        r={r}
                        fill={clusterColor}
                        stroke={isSelected ? "#ffffff" : node.risk_score >= 70 ? "#ef4444" : "#1e293b"}
                        strokeWidth={isSelected ? 2.5 : 1.5}
                        className="hover:opacity-80"
                      />
                      {(isSelected || node.risk_score >= 70) && (
                        <text
                          x={node.x}
                          y={node.y - r - 4}
                          fill="#f8fafc"
                          fontSize="9"
                          fontWeight="bold"
                          textAnchor="middle"
                          className="pointer-events-none drop-shadow"
                        >
                          {node.name.length > 18 ? node.name.slice(0, 16) + "…" : node.name}
                        </text>
                      )}
                    </g>
                  );
                })}
              </svg>

              {/* Legend Overlay */}
              <div className="absolute bottom-3 left-3 bg-navy-950/80 backdrop-blur-sm px-3 py-2 rounded-lg border border-navy-800 text-[11px] text-navy-300 flex items-center gap-3">
                <span className="flex items-center gap-1">
                  <span className="w-2.5 h-2.5 rounded-full bg-pink-500 inline-block" />
                  Temporal Drift Emergence
                </span>
                <span className="flex items-center gap-1">
                  <span className="w-2.5 h-2.5 rounded-full bg-red-500 inline-block" />
                  Known Collusive Link
                </span>
                <span className="flex items-center gap-1">
                  <span className="w-2 h-0.5 border-t border-dashed border-white inline-block" />
                  Shared Director/Address
                </span>
              </div>
            </div>
          </div>

          {/* Right Panel: Selected Vendor Detail & Emerging Cartel Ring Alerts */}
          <div className="space-y-6">
            {/* Inspector Card */}
            <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-5 shadow-card">
              <div className="flex items-center justify-between pb-3 border-b border-surface-200 dark:border-navy-800">
                <div className="flex items-center gap-2">
                  <Building2 size={16} className="text-indigo-500" />
                  <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                    Vendor Dossier
                  </h3>
                </div>
                {selectedNode && (
                  <RiskBadge level={selectedNode.risk_category} score={selectedNode.risk_score} />
                )}
              </div>

              {selectedNode ? (
                <div className="mt-4 space-y-4">
                  <div>
                    <h4 className="text-base font-bold text-surface-900 dark:text-white leading-snug">
                      {selectedNode.name}
                    </h4>
                    <p className="text-xs text-surface-500 dark:text-navy-400 font-mono mt-0.5">
                      Reg: {selectedNode.reg_number}
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="bg-surface-200/50 dark:bg-navy-950/60 p-2.5 rounded-xl border border-surface-200 dark:border-navy-800">
                      <span className="text-surface-400 dark:text-navy-500 block text-[10px] uppercase font-bold">
                        Win Rate
                      </span>
                      <span className="text-base font-extrabold text-surface-800 dark:text-navy-200">
                        {selectedNode.win_rate}%
                      </span>
                      <span className="text-[10px] text-surface-500 dark:text-navy-400 block">
                        {selectedNode.wins_count} wins / {selectedNode.bids_count} bids
                      </span>
                    </div>

                    <div className="bg-surface-200/50 dark:bg-navy-950/60 p-2.5 rounded-xl border border-surface-200 dark:border-navy-800">
                      <span className="text-surface-400 dark:text-navy-500 block text-[10px] uppercase font-bold">
                        Co-Bid Connections
                      </span>
                      <span className="text-base font-extrabold text-indigo-500">
                        {selectedNode.degree} partners
                      </span>
                      <span className="text-[10px] text-surface-500 dark:text-navy-400 block">
                        Community #{selectedNode.cluster_id}
                      </span>
                    </div>
                  </div>

                  {/* Connected Co-Bidders */}
                  <div>
                    <span className="text-xs font-semibold text-surface-700 dark:text-navy-300 block mb-2">
                      Co-Bidding Cohort ({connectedVendors.length})
                    </span>
                    <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                      {connectedVendors.map(({ vendor, link }, idx) => (
                        <div
                          key={`cobid-${idx}`}
                          onClick={() => setSelectedNode(vendor!)}
                          className="flex items-center justify-between p-2 rounded-lg bg-surface-200/40 hover:bg-surface-200 dark:bg-navy-950/40 dark:hover:bg-navy-800/80 cursor-pointer transition-colors text-xs border border-transparent hover:border-indigo-500/30"
                        >
                          <div className="min-w-0 pr-2">
                            <span className="font-medium text-surface-800 dark:text-navy-200 truncate block">
                              {vendor?.name}
                            </span>
                            <span className="text-[10px] text-surface-400 dark:text-navy-500">
                              {link.co_bid_count} joint tenders • W: {link.weight.toFixed(2)}
                            </span>
                          </div>
                          <div className="flex items-center gap-1.5 flex-shrink-0">
                            {link.shared_director && (
                              <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-amber-500/20 text-amber-400 border border-amber-500/30">
                                DIR
                              </span>
                            )}
                            {link.temporal_drift_score >= 45 && (
                              <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-pink-500/20 text-pink-400 border border-pink-500/30">
                                DRIFT {link.temporal_drift_score.toFixed(0)}
                              </span>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <Link
                    to={`/vendors/${selectedNode.id}`}
                    className="inline-flex items-center justify-center gap-1.5 w-full py-2 rounded-xl text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white transition-colors shadow-sm"
                  >
                    View Complete Vendor Profile <ExternalLink size={13} />
                  </Link>

                  {exploreResult && (
                    <div className="mt-3 p-3 rounded-xl bg-indigo-500/5 border border-indigo-500/20 space-y-2 text-xs">
                      <div className="flex items-center justify-between font-bold text-indigo-500">
                        <span>{exploreResult.mode.toUpperCase()} Traversal (Depth ≤ {exploreResult.max_depth})</span>
                        <button onClick={() => setExploreResult(null)} className="text-[10px] underline">Clear</button>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {exploreResult.traversal_order.map((step, i) => (
                          <span key={step.vendor_id} className="px-2 py-0.5 rounded bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 font-mono text-[10px]">
                            {i + 1}. {step.name} (d={step.depth})
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {data?.bipartite_stats && (
                    <div className="mt-2 text-[10px] text-surface-500 dark:text-navy-400 flex flex-wrap gap-2">
                      <span>Observed edges: <strong>{data.bipartite_stats.observed_edges}</strong></span>
                      <span>·</span>
                      <span>Inferred co-bid edges: <strong>{data.bipartite_stats.inferred_edges}</strong></span>
                      <span>·</span>
                      <span>Bipartite tenders: <strong>{data.bipartite_stats.tender_nodes}</strong></span>
                    </div>
                  )}
                </div>
              ) : (
                <div className="py-8 text-center text-xs text-surface-400 dark:text-navy-500">
                  Select any vendor node on the graph to inspect its cartel profile.
                </div>
              )}
            </div>

            {/* Emerging Cartel Ring Alerts */}
            <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-5 shadow-card">
              <div className="flex items-center justify-between pb-3 border-b border-surface-200 dark:border-navy-800">
                <div className="flex items-center gap-2">
                  <ShieldAlert size={16} className="text-pink-500" />
                  <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                    Emerging Cartel Alerts
                  </h3>
                </div>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-pink-500/10 text-pink-500 border border-pink-500/20">
                  Δ(t) Drift
                </span>
              </div>

              <div className="mt-3 space-y-2.5 max-h-60 overflow-y-auto pr-1">
                {data?.emerging_cartels && data.emerging_cartels.length > 0 ? (
                  data.emerging_cartels.map((cartel, idx) => (
                    <div
                      key={`emerge-${idx}`}
                      className="p-3 rounded-xl bg-pink-500/5 dark:bg-pink-950/20 border border-pink-500/20 space-y-2"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <span className="text-xs font-bold text-surface-900 dark:text-white block">
                            {cartel.vendor_a.name} ↔ {cartel.vendor_b.name}
                          </span>
                          <span className="text-[10px] text-surface-500 dark:text-navy-400">
                            {cartel.co_bid_count} joint tenders • Emergence Drift Score: {cartel.drift_score.toFixed(1)}/100
                          </span>
                        </div>
                        <span className="px-1.5 py-0.5 rounded text-[9px] font-extrabold bg-pink-500 text-white flex-shrink-0">
                          {cartel.risk_tier}
                        </span>
                      </div>

                      <p className="text-[11px] text-pink-700 dark:text-pink-300 leading-tight bg-pink-500/10 p-2 rounded-lg font-mono">
                        {cartel.recommended_action}
                      </p>
                    </div>
                  ))
                ) : (
                  <div className="py-6 text-center text-xs text-surface-400 dark:text-navy-500">
                    No emerging cartel drift alerts flagged under current filter parameters.
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Edge Details Modal */}
      {selectedEdge && (
        <EdgeDetailsModal
          link={selectedEdge.link}
          sourceNode={selectedEdge.source}
          targetNode={selectedEdge.target}
          onClose={() => setSelectedEdge(null)}
        />
      )}

      {/* Vendor Group Investigation Timeline (Feature 2) */}
      {timeline && (
        <div className="card-elevated p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Clock size={18} className="text-indigo-500" />
              <div>
                <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                  Vendor Group Investigation Timeline
                </h3>
                <p className="text-xs text-surface-500 dark:text-navy-400">
                  {timeline.pattern_label} · {timeline.participating_vendors_count} participating vendors · {timeline.awarded_tenders_count} awards
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <input type="date" value={tlStart} onChange={(e) => setTlStart(e.target.value)} className="input py-1 text-xs" aria-label="Timeline start date" />
              <span className="text-surface-400">to</span>
              <input type="date" value={tlEnd} onChange={(e) => setTlEnd(e.target.value)} className="input py-1 text-xs" aria-label="Timeline end date" />
            </div>
          </div>

          {timeline.observed_winner_sequence?.length > 0 && (
            <div className="p-3 rounded-xl bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700 text-xs space-y-1">
              <p className="text-[10px] font-bold uppercase text-surface-400">Observed Winner Sequence</p>
              <p className="font-mono font-semibold text-indigo-500">
                {timeline.observed_winner_sequence.join(" → ")}
              </p>
              <p className="text-[11px] text-surface-500 dark:text-navy-400">{timeline.disclaimer}</p>
            </div>
          )}

          <div className="space-y-2 max-h-72 overflow-y-auto pr-1 text-xs">
            {(timeline.events || []).slice(-25).reverse().map((ev: any, idx: number) => (
              <div key={idx} className="p-2.5 rounded-xl bg-surface-50 dark:bg-navy-800/50 border border-surface-200 dark:border-navy-700 flex flex-wrap items-center justify-between gap-2">
                <div className="min-w-0">
                  <span className="font-mono text-[11px] text-surface-400 mr-2">{ev.date}</span>
                  <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase mr-2 ${ev.event_type === "relationship_observed" ? "bg-rose-500/15 text-rose-500" : "bg-indigo-500/15 text-indigo-500"}`}>
                    {ev.event_type.replace(/_/g, " ")}
                  </span>
                  {ev.tender_id ? (
                    <Link to={`/tenders/${ev.tender_id}`} className="font-semibold text-surface-900 dark:text-white hover:text-indigo-500">
                      {ev.title}
                    </Link>
                  ) : (
                    <span className="font-semibold text-surface-900 dark:text-white">{ev.title}</span>
                  )}
                </div>
                {ev.winner_name && (
                  <span className="font-mono text-[11px] text-emerald-600 dark:text-emerald-400">
                    Winner: {ev.winner_name}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

