/**
 * Examiner Demo Banner & Viva Walkthrough Modal
 *
 * Provides a 1-click automated demonstration and plain-language explanation
 * for external examiners and professors during viva/project presentations.
 */
import { useState, useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  Sparkles, Play, HelpCircle, CheckCircle2, AlertOctagon,
  Award, Copy, Check, X, ShieldAlert, ArrowRight, Lightbulb
} from "lucide-react";
import toast from "react-hot-toast";

export interface DemoScript {
  pageTitle: string;
  patentClaim?: string;
  badge?: string;
  whatIsDone: string;
  whyDone: string;
  useAndImpact: string;
  examinerScript: string;
}

interface Props {
  script: DemoScript;
  onRunDemo?: () => void | Promise<void>;
  isRunning?: boolean;
}

export default function ExaminerDemoBanner({ script, onRunDemo, isRunning = false }: Props) {
  const [modalOpen, setModalOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const [searchParams, setSearchParams] = useSearchParams();

  const handleTrigger = async () => {
    if (onRunDemo) {
      await onRunDemo();
    }
    setModalOpen(true);
  };

  useEffect(() => {
    if (searchParams.get("autoDemo") === "true") {
      const timer = setTimeout(() => {
        handleTrigger();
        searchParams.delete("autoDemo");
        setSearchParams(searchParams, { replace: true });
      }, 600);
      return () => clearTimeout(timer);
    }
  }, [searchParams]);

  const handleCopy = () => {
    navigator.clipboard.writeText(script.examinerScript);
    setCopied(true);
    toast.success("Examiner viva script copied to clipboard!");
    setTimeout(() => setCopied(false), 2500);
  };

  return (
    <>
      {/* ── Prominent Top Demo Banner ────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        className="rounded-2xl border border-indigo-500/40 bg-gradient-to-r from-indigo-950/70 via-purple-950/60 to-navy-900/80 p-4 shadow-lg backdrop-blur-md relative overflow-hidden"
      >
        <div className="absolute top-0 right-0 w-64 h-32 bg-indigo-500/10 rounded-full blur-2xl pointer-events-none" />

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 relative z-10">
          <div className="flex items-start sm:items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-600 to-purple-600 flex items-center justify-center text-white shadow-glow-indigo flex-shrink-0 animate-pulse">
              <Sparkles size={20} />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="text-sm font-bold text-white flex items-center gap-1.5">
                  1-Click Examiner Demo: {script.pageTitle}
                </h3>
                {script.patentClaim && (
                  <span className="text-[10px] font-extrabold px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 uppercase tracking-wider">
                    {script.patentClaim}
                  </span>
                )}
                {script.badge && (
                  <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                    {script.badge}
                  </span>
                )}
              </div>
              <p className="text-xs text-indigo-200/80 mt-0.5">
                Click the demo button to automatically execute this feature and view the plain-language viva explanation script.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 flex-shrink-0">
            <button
              onClick={() => setModalOpen(true)}
              className="px-3 py-2 rounded-xl text-xs font-semibold text-indigo-300 hover:text-white bg-indigo-950/60 hover:bg-indigo-900/60 border border-indigo-700/50 transition-colors flex items-center gap-1.5"
            >
              <HelpCircle size={14} /> Explain Feature
            </button>
            <button
              onClick={handleTrigger}
              disabled={isRunning}
              className="px-4 py-2 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-indigo-600 via-purple-600 to-pink-600 hover:from-indigo-500 hover:to-pink-500 shadow-glow-indigo transition-all transform hover:scale-[1.03] active:scale-[0.98] flex items-center gap-2 disabled:opacity-50"
            >
              <Play size={14} className={isRunning ? "animate-spin" : "fill-white"} />
              {isRunning ? "Running Live Demo…" : "⚡ Run 1-Click Demo"}
            </button>
          </div>
        </div>
      </motion.div>

      {/* ── Examiner Walkthrough Modal ────────────────────────────────────────── */}
      <AnimatePresence>
        {modalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy-950/80 backdrop-blur-md overflow-y-auto">
            <motion.div
              initial={{ opacity: 0, scale: 0.94, y: 15 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.94, y: 15 }}
              className="w-full max-w-3xl rounded-2xl bg-navy-900 border border-indigo-500/40 shadow-2xl overflow-hidden my-8"
            >
              {/* Header */}
              <div className="p-5 border-b border-navy-800 bg-gradient-to-r from-navy-900 via-indigo-950/50 to-navy-900 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-xl bg-indigo-600/30 border border-indigo-500/40 flex items-center justify-center text-indigo-300">
                    <Award size={20} />
                  </div>
                  <div>
                    <h2 className="text-base font-extrabold text-white flex items-center gap-2">
                      Examiner Viva Walkthrough: {script.pageTitle}
                    </h2>
                    <p className="text-xs text-navy-400">
                      Simple explanation, purpose, and exact speaking script for your project presentation.
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setModalOpen(false)}
                  className="p-1.5 rounded-lg text-navy-400 hover:text-white hover:bg-navy-800 transition-colors"
                >
                  <X size={18} />
                </button>
              </div>

              {/* Body */}
              <div className="p-6 space-y-5 max-h-[75vh] overflow-y-auto">
                {/* 1. What Just Happened */}
                <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/5 p-4 space-y-1.5">
                  <div className="flex items-center gap-2 text-indigo-400 font-bold text-xs uppercase tracking-wider">
                    <CheckCircle2 size={16} /> 1. What is done right now? (Simple Words)
                  </div>
                  <p className="text-sm text-navy-100 font-medium leading-relaxed">
                    {script.whatIsDone}
                  </p>
                </div>

                {/* 2. Why Did We Do This */}
                <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4 space-y-1.5">
                  <div className="flex items-center gap-2 text-amber-400 font-bold text-xs uppercase tracking-wider">
                    <Lightbulb size={16} /> 2. Why did we do this? (Real World Problem)
                  </div>
                  <p className="text-sm text-navy-200 leading-relaxed">
                    {script.whyDone}
                  </p>
                </div>

                {/* 3. Use and Impact */}
                <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4 space-y-1.5">
                  <div className="flex items-center gap-2 text-emerald-400 font-bold text-xs uppercase tracking-wider">
                    <ShieldAlert size={16} /> 3. Why is this impressive & non-existing in other projects?
                  </div>
                  <p className="text-sm text-navy-200 leading-relaxed">
                    {script.useAndImpact}
                  </p>
                </div>

                {/* 4. Exact Viva Speech Box */}
                <div className="rounded-xl border border-purple-500/30 bg-purple-950/20 p-4 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-extrabold text-purple-300 uppercase tracking-wider flex items-center gap-1.5">
                      <Sparkles size={14} className="text-pink-400" /> 4. What to say to the Examiner (Exact Viva Script)
                    </span>
                    <button
                      onClick={handleCopy}
                      className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-purple-600/30 hover:bg-purple-600/50 text-purple-200 border border-purple-500/40 transition-colors flex items-center gap-1.5"
                    >
                      {copied ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
                      {copied ? "Copied!" : "Copy Script"}
                    </button>
                  </div>
                  <div className="p-3.5 rounded-lg bg-navy-950/90 border border-navy-800 text-sm font-medium text-purple-100 leading-relaxed italic select-all">
                    "{script.examinerScript}"
                  </div>
                </div>
              </div>

              {/* Footer */}
              <div className="p-4 border-t border-navy-800 bg-navy-950/60 flex items-center justify-between">
                <span className="text-xs text-navy-400">
                  Tip: Keep this open or copy the script to review during your defense.
                </span>
                <button
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-1.5 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-500 transition-colors"
                >
                  Done / Close
                </button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
