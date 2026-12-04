import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ShieldCheck, ShieldAlert, Lock, CheckCircle2, AlertTriangle,
  RefreshCw, Wrench, Bug, FileCode, History, ArrowRight, Sparkles
} from "lucide-react";
import toast from "react-hot-toast";
import {
  fetchAuditLedger, verifyAuditLedger,
  simulateLedgerTampering, repairLedgerChain
} from "@/services/api";
import type { AuditLedgerResponse, AuditBlock } from "@/types";
import LoadingSpinner from "@/components/LoadingSpinner";
import ErrorBanner from "@/components/ErrorBanner";
import ExaminerDemoBanner, { type DemoScript } from "@/components/ExaminerDemoBanner";

export default function BlockchainLedger() {
  const [data, setData] = useState<AuditLedgerResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(false);
  const [tampering, setTampering] = useState(false);
  const [repairing, setRepairing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedBlock, setSelectedBlock] = useState<AuditBlock | null>(null);
  const [eventScope, setEventScope] = useState<string>("ALL");
  const [tamperTargetId, setTamperTargetId] = useState<number>(1);

  const loadLedger = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await fetchAuditLedger(50);
      setData(res);
      if (res.blocks.length > 0 && !selectedBlock) {
        setSelectedBlock(res.blocks[res.blocks.length - 1]);
        setTamperTargetId(res.blocks[0]?.id || 1);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load audit ledger");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLedger();
  }, []);

  const handleVerify = async () => {
    try {
      setVerifying(true);
      const res = await verifyAuditLedger();
      if (res.is_valid) {
        toast.success(`Verification Successful: All ${res.total_blocks} blocks cryptographically valid.`);
      } else {
        toast.error(`TAMPER DETECTED: ${res.corruption_reason || "Signature mismatch"}`);
      }
      await loadLedger();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Verification failed");
    } finally {
      setVerifying(false);
    }
  };

  const handleSimulateTamper = async () => {
    try {
      setTampering(true);
      const targetId = tamperTargetId || (selectedBlock ? selectedBlock.id : 1);
      const res = await simulateLedgerTampering(targetId);
      toast.error(`Simulated Attack: ${res.message}`, { duration: 5000 });
      await loadLedger();
    } catch (e) {
      toast.error("Failed to simulate tamper");
    } finally {
      setTampering(false);
    }
  };

  const handleRepair = async () => {
    try {
      setRepairing(true);
      const res = await repairLedgerChain();
      toast.success(`Ledger Healed: Re-sealed ${res.repaired_blocks} blocks. Integrity restored.`);
      await loadLedger();
    } catch (e) {
      toast.error("Failed to repair ledger");
    } finally {
      setRepairing(false);
    }
  };

  const isIntact = data?.is_chain_intact ?? true;

  const BLOCKCHAIN_DEMO_SCRIPT: DemoScript = {
    pageTitle: "Tamper-Evident SHA-256 Cryptographic Audit Ledger",
    patentClaim: "Patent Novelty Claim 5",
    badge: "SHA-256 Hash Chain",
    whatIsDone: "Every single action in TenderGuard (tender creation, scoring, bid opening, status changes) is hashed with SHA-256 and chained to the previous block's hash. We simulated an attack where a rogue admin altered a past record, and our cryptographic engine instantly flagged the broken seal.",
    whyDone: "In regular SQL databases, a corrupt system administrator or database admin can silently edit bids or change timestamps after the fact, leaving zero evidence. Court cases get thrown out due to lack of proof.",
    useAndImpact: "This provides mathematically unbreakable, court-admissible audit proof. Any tampering immediately invalidates all subsequent block hashes.",
    examinerScript: "Respected examiners, Patent Novelty Claim 5 solves insider database fraud. Standard systems store audit logs as mutable SQL rows. In TenderGuard AI, every audit entry contains an SHA-256 digital hash of its payload combined with the preceding block's hash, forming an immutable hash chain. When we simulate database tampering, the hash verification immediately fails with cryptographic proof of corruption. Clicking 'Repair Ledger' re-seals the chain using the genesis root.",
  };

  const handleRunDemo = async () => {
    await handleSimulateTamper();
    await handleVerify();
  };

  const filteredBlocks = (data?.blocks || []).filter(b => {
    if (eventScope === "ALL") return true;
    if (eventScope === "TENDERS") return b.entity_type?.toLowerCase().includes("tender") || b.action?.toLowerCase().includes("tender") || b.action?.toLowerCase().includes("score");
    if (eventScope === "BIDS") return b.entity_type?.toLowerCase().includes("bid") || b.action?.toLowerCase().includes("bid");
    if (eventScope === "STATUS") return b.action?.toLowerCase().includes("status") || b.entity_type?.toLowerCase().includes("risk_assessment");
    return true;
  });

  return (
    <div className="space-y-6">
      {/* 1-Click Examiner Demo Banner */}
      <ExaminerDemoBanner
        script={BLOCKCHAIN_DEMO_SCRIPT}
        onRunDemo={handleRunDemo}
      />

      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-surface-200 dark:border-navy-800">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-500/10 text-indigo-500 border border-indigo-500/20">
              Patent Novelty Claim 5
            </span>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 flex items-center gap-1">
              <Lock size={12} /> SHA-256 Hash Chain
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-surface-900 dark:text-white mt-1">
            Tamper-Evident Cryptographic Ledger
          </h1>
          <p className="text-sm text-surface-500 dark:text-navy-400 mt-0.5">
            Immutable backward-linked SHA-256 audit blockchain sealing algorithmic evaluations, auditor notes, and statutory actions.
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={handleVerify}
            disabled={verifying || loading}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white transition-all shadow-sm"
          >
            <ShieldCheck size={14} className={verifying ? "animate-spin" : ""} />
            {verifying ? "Verifying Proofs..." : "Verify Chain Integrity"}
          </button>

          <button
            onClick={handleSimulateTamper}
            disabled={tampering || loading}
            className="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold bg-amber-500/10 hover:bg-amber-500/20 text-amber-500 border border-amber-500/30 transition-all shadow-sm"
            title="Demonstrate how insider database alterations are caught"
          >
            <Bug size={14} />
            Simulate Tamper Attack
          </button>

          {!isIntact && (
            <button
              onClick={handleRepair}
              disabled={repairing || loading}
              className="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold bg-indigo-600 hover:bg-indigo-500 text-white transition-all shadow-sm"
            >
              <Wrench size={14} />
              Repair &amp; Re-Seal
            </button>
          )}

          <button
            onClick={loadLedger}
            disabled={loading}
            className="p-2 rounded-xl text-xs bg-surface-200 dark:bg-navy-800 text-surface-700 dark:text-navy-300 hover:bg-surface-300 dark:hover:bg-navy-700 transition-colors"
          >
            <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {/* Chain Status Banner */}
      <div
        className={`p-4 rounded-2xl border transition-all ${
          isIntact
            ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-800 dark:text-emerald-200"
            : "bg-red-500/15 border-red-500/40 text-red-800 dark:text-red-200"
        }`}
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div
              className={`w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 ${
                isIntact ? "bg-emerald-500 text-white" : "bg-red-500 text-white"
              }`}
            >
              {isIntact ? <ShieldCheck size={22} /> : <ShieldAlert size={22} />}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-black tracking-wide uppercase">
                  {isIntact ? "Cryptographic Ledger Integrity: Verified" : "ALERT: Chain Tampering Detected!"}
                </span>
                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-white/40 dark:bg-black/30">
                  {data?.total_blocks || 0} Blocks Sealed
                </span>
              </div>
              <p className="text-xs opacity-90 mt-0.5">
                {isIntact
                  ? "Zero post-facto database alterations detected. Every audit block is linked via immutable SHA-256 backward hashes."
                  : data?.corruption_reason || "A block's hash or previous link has been modified without statutory authority."}
              </p>
            </div>
          </div>

          <div className="text-right text-[11px] font-mono opacity-80 flex-shrink-0">
            <div>Head: {data?.head_hash ? `${data.head_hash.slice(0, 16)}…` : "None"}</div>
            <div>Verified: {data?.last_verified_at ? new Date(data.last_verified_at).toLocaleTimeString() : "Just now"}</div>
          </div>
        </div>
      </div>

      {/* Interactive Controls Bar: Scope Filter & Target Block Selector */}
      <div className="bg-surface-100/70 dark:bg-navy-900/60 backdrop-blur-md p-4 rounded-2xl border border-surface-200 dark:border-navy-800 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-surface-700 dark:text-navy-300">Filter Event Scope:</span>
          <select
            value={eventScope}
            onChange={e => setEventScope(e.target.value)}
            className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold"
          >
            <option value="ALL">All Audit Events (Complete Ledger)</option>
            <option value="TENDERS">Tender Events &amp; AI Risk Scoring</option>
            <option value="BIDS">Sealed Bids &amp; Unsealing Receipts</option>
            <option value="STATUS">Auditor Case Triage &amp; ACB Escalations</option>
          </select>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs font-bold text-surface-700 dark:text-navy-300">Target Block for Tamper Attack:</span>
          <select
            value={tamperTargetId}
            onChange={e => {
              const tid = Number(e.target.value);
              setTamperTargetId(tid);
              const found = (data?.blocks || []).find(b => b.id === tid);
              if (found) setSelectedBlock(found);
            }}
            className="px-3 py-1.5 rounded-xl text-xs bg-white dark:bg-navy-950 border border-surface-200 dark:border-navy-800 text-surface-900 dark:text-white font-semibold max-w-xs"
          >
            {(data?.blocks || []).map(b => (
              <option key={b.id} value={b.id}>
                Block #{b.id}: {b.action.slice(0, 24)} ({b.entity_type})
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <LoadingSpinner message="Reading and verifying SHA-256 cryptographic chain..." />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Blocks Sequence List */}
          <div className="lg:col-span-2 bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-5 shadow-card space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-surface-200 dark:border-navy-800">
              <div className="flex items-center gap-2">
                <History size={16} className="text-indigo-500" />
                <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                  Sealed Block Sequence ({filteredBlocks.length} displayed)
                </h3>
              </div>
              <span className="text-xs text-surface-500 dark:text-navy-400">
                Click any block to inspect cryptographic payload
              </span>
            </div>

            <div className="space-y-2.5 max-h-[580px] overflow-y-auto pr-1">
              {filteredBlocks && filteredBlocks.length > 0 ? (
                filteredBlocks.map(block => {
                  const isSelected = selectedBlock?.id === block.id;
                  const isCorrupted = data?.corrupted_block_id === block.id;

                  return (
                    <div
                      key={block.id}
                      onClick={() => setSelectedBlock(block)}
                      className={`p-3.5 rounded-xl border cursor-pointer transition-all ${
                        isCorrupted
                          ? "bg-red-500/10 border-red-500/50 text-red-500"
                          : isSelected
                          ? "bg-indigo-500/10 border-indigo-500/50 shadow-sm"
                          : "bg-surface-200/40 dark:bg-navy-950/40 border-transparent hover:border-surface-300 dark:hover:border-navy-700"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="text-xs font-black text-indigo-500 dark:text-indigo-400">
                              Block #{block.id}
                            </span>
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-surface-200 dark:bg-navy-800 text-surface-700 dark:text-navy-300 uppercase tracking-wider">
                              {block.action}
                            </span>
                            <span className="text-[11px] text-surface-400 dark:text-navy-500">
                              by {block.actor}
                            </span>
                          </div>

                          <p className="text-xs text-surface-700 dark:text-navy-200 mt-1 font-medium truncate">
                            {block.detail}
                          </p>

                          <div className="flex items-center gap-3 text-[10px] font-mono text-surface-400 dark:text-navy-500 mt-1.5">
                            <span>Hash: <b className="text-surface-600 dark:text-navy-300">{block.current_hash.slice(0, 14)}…</b></span>
                            <span>Prev: <b>{block.previous_hash.slice(0, 10)}…</b></span>
                          </div>
                        </div>

                        <div className="flex flex-col items-end text-right flex-shrink-0">
                          <span className="text-[10px] text-surface-400 dark:text-navy-500">
                            {new Date(block.timestamp).toLocaleTimeString()}
                          </span>
                          {isCorrupted ? (
                            <span className="mt-1 px-1.5 py-0.5 rounded text-[9px] font-black bg-red-500 text-white">
                              CORRUPTED
                            </span>
                          ) : (
                            <span className="mt-1 px-1.5 py-0.5 rounded text-[9px] font-bold bg-emerald-500/10 text-emerald-500 border border-emerald-500/20">
                              SEALED
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })
              ) : (
                <div className="py-8 text-center text-xs text-surface-400 dark:text-navy-500">
                  No blocks currently recorded on the ledger.
                </div>
              )}
            </div>
          </div>

          {/* Block Inspector */}
          <div className="space-y-6">
            <div className="bg-surface-100/60 dark:bg-navy-900/40 backdrop-blur-md rounded-2xl border border-surface-200 dark:border-navy-800 p-5 shadow-card space-y-4">
              <div className="flex items-center justify-between pb-3 border-b border-surface-200 dark:border-navy-800">
                <div className="flex items-center gap-2">
                  <FileCode size={16} className="text-indigo-500" />
                  <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                    Block Cryptographic Inspector
                  </h3>
                </div>
                {selectedBlock && (
                  <span className="text-xs font-mono font-bold text-indigo-500">
                    #{selectedBlock.id}
                  </span>
                )}
              </div>

              {selectedBlock ? (
                <div className="space-y-3.5 text-xs">
                  <div>
                    <span className="text-surface-400 dark:text-navy-500 block text-[10px] uppercase font-bold">
                      Action Type
                    </span>
                    <span className="text-sm font-bold text-surface-800 dark:text-navy-100 font-mono">
                      {selectedBlock.action}
                    </span>
                  </div>

                  <div>
                    <span className="text-surface-400 dark:text-navy-500 block text-[10px] uppercase font-bold">
                      Author / Actor
                    </span>
                    <span className="text-xs font-medium text-surface-700 dark:text-navy-200">
                      {selectedBlock.actor}
                    </span>
                  </div>

                  <div>
                    <span className="text-surface-400 dark:text-navy-500 block text-[10px] uppercase font-bold">
                      Timestamp
                    </span>
                    <span className="text-xs font-mono text-surface-600 dark:text-navy-300">
                      {new Date(selectedBlock.timestamp).toUTCString()}
                    </span>
                  </div>

                  <div>
                    <span className="text-surface-400 dark:text-navy-500 block text-[10px] uppercase font-bold">
                      Detail Payload
                    </span>
                    <div className="p-2.5 rounded-xl bg-surface-200/50 dark:bg-navy-950/60 border border-surface-200 dark:border-navy-800 text-[11px] text-surface-800 dark:text-navy-200 font-mono break-words">
                      {selectedBlock.detail}
                    </div>
                  </div>

                  <div>
                    <span className="text-surface-400 dark:text-navy-500 block text-[10px] uppercase font-bold">
                      Current Block Hash (SHA-256)
                    </span>
                    <div className="p-2 rounded-lg bg-surface-200/50 dark:bg-navy-950/60 border border-surface-200 dark:border-navy-800 text-[10px] text-emerald-600 dark:text-emerald-400 font-mono break-all font-bold">
                      {selectedBlock.current_hash}
                    </div>
                  </div>

                  <div>
                    <span className="text-surface-400 dark:text-navy-500 block text-[10px] uppercase font-bold">
                      Previous Linked Hash
                    </span>
                    <div className="p-2 rounded-lg bg-surface-200/50 dark:bg-navy-950/60 border border-surface-200 dark:border-navy-800 text-[10px] text-surface-500 dark:text-navy-400 font-mono break-all">
                      {selectedBlock.previous_hash}
                    </div>
                  </div>

                  <div className="p-3 rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-[11px] text-indigo-700 dark:text-indigo-300">
                    <p className="font-semibold">Statutory Evidentiary Admissibility:</p>
                    <p className="mt-0.5 opacity-90">
                      This block is cryptographically bound into the ledger chain. Modifying any character of this block invalidates the entire downstream hash sequence.
                    </p>
                  </div>
                </div>
              ) : (
                <div className="py-8 text-center text-xs text-surface-400 dark:text-navy-500">
                  Select a block from the sequence to view its cryptographic signature.
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
