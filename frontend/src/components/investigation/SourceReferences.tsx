import { useState, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Link2, FileText, Users, Building2, ExternalLink,
  Copy, CheckCircle, BookOpen, Hash, Calendar, Database
} from "lucide-react";
import { Link } from "react-router-dom";

export interface SourceReference {
  id: string;
  type: "tender" | "vendor" | "relationship" | "assessment" | "document" | "external";
  title: string;
  reference_id?: number;
  url?: string;
  accessed_date: string;
  metadata?: {
    department?: string;
    risk_score?: number;
    author?: string;
    observation_date?: string;
    confidence?: number;
  };
  citation_text?: string;
}

interface SourceReferencesProps {
  references: SourceReference[];
  reportTitle?: string;
  onAddReference?: (ref: SourceReference) => void;
  citationStyle?: "apa" | "ieee" | "chicago";
}

const SOURCE_ICONS: Record<SourceReference["type"], any> = {
  tender: FileText,
  vendor: Building2,
  relationship: Users,
  assessment: Database,
  document: BookOpen,
  external: Link2,
};

const SOURCE_COLORS: Record<SourceReference["type"], string> = {
  tender: "text-indigo-600 dark:text-indigo-400 bg-indigo-500/10",
  vendor: "text-purple-600 dark:text-purple-400 bg-purple-500/10",
  relationship: "text-rose-600 dark:text-rose-400 bg-rose-500/10",
  assessment: "text-amber-600 dark:text-amber-400 bg-amber-500/10",
  document: "text-emerald-600 dark:text-emerald-400 bg-emerald-500/10",
  external: "text-blue-600 dark:text-blue-400 bg-blue-500/10",
};

export default function SourceReferences({
  references,
  reportTitle = "Investigation Report",
  onAddReference,
  citationStyle = "apa",
}: SourceReferencesProps) {
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [selectedType, setSelectedType] = useState<SourceReference["type"] | "all">("all");

  // Generate citation text based on style
  const generateCitation = (ref: SourceReference): string => {
    const date = new Date(ref.accessed_date).toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
      day: "numeric",
    });

    switch (citationStyle) {
      case "apa":
        if (ref.type === "tender") {
          return `Tender #${ref.reference_id}. (${date}). ${ref.title}. ${ref.metadata?.department || "Department"}. Retrieved from TenderGuard AI System.`;
        } else if (ref.type === "vendor") {
          return `Vendor Profile #${ref.reference_id}. (${date}). ${ref.title}. TenderGuard AI Vendor Registry.`;
        } else if (ref.type === "relationship") {
          return `Vendor Relationship Analysis. (${date}). ${ref.title}. TenderGuard AI Network Graph (Confidence: ${((ref.metadata?.confidence || 0) * 100).toFixed(0)}%).`;
        } else if (ref.type === "assessment") {
          return `Risk Assessment #${ref.reference_id}. (${date}). ${ref.title}. TenderGuard AI Risk Scoring Engine (Score: ${ref.metadata?.risk_score || "N/A"}).`;
        }
        return `${ref.title}. (${date}). Retrieved from ${ref.url || "TenderGuard AI System"}.`;

      case "ieee":
        const refNum = references.indexOf(ref) + 1;
        return `[${refNum}] ${ref.title}, accessed ${date}. ${ref.url ? `Available: ${ref.url}` : "TenderGuard AI System."}`;

      case "chicago":
        if (ref.type === "tender") {
          return `"${ref.title}," Tender #${ref.reference_id}, ${ref.metadata?.department}, accessed ${date}, TenderGuard AI System.`;
        }
        return `"${ref.title}," accessed ${date}, ${ref.url || "TenderGuard AI System"}.`;

      default:
        return ref.citation_text || `${ref.title} (${date})`;
    }
  };

  const handleCopy = (ref: SourceReference) => {
    const citation = generateCitation(ref);
    navigator.clipboard.writeText(citation);
    setCopiedId(ref.id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleCopyAll = () => {
    const allCitations = references
      .map((ref, idx) => `${idx + 1}. ${generateCitation(ref)}`)
      .join("\n\n");
    navigator.clipboard.writeText(allCitations);
    setCopiedId("all");
    setTimeout(() => setCopiedId(null), 2000);
  };

  // Group references by type
  const groupedReferences = useMemo(() => {
    const groups: Record<string, SourceReference[]> = {
      tender: [],
      vendor: [],
      relationship: [],
      assessment: [],
      document: [],
      external: [],
    };

    references.forEach((ref) => {
      groups[ref.type].push(ref);
    });

    return groups;
  }, [references]);

  const filteredReferences = selectedType === "all" ? references : groupedReferences[selectedType];

  if (references.length === 0) {
    return (
      <div className="card-elevated text-center py-12">
        <BookOpen size={40} className="mx-auto text-surface-300 dark:text-navy-700 mb-3" />
        <p className="text-sm text-surface-600 dark:text-navy-400">
          No source references recorded yet.
        </p>
        <p className="text-xs text-surface-400 dark:text-navy-500 mt-1">
          References will be automatically tracked as evidence is collected.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="card-elevated p-5 backdrop-blur-md">
        <div className="flex items-center justify-between gap-4 mb-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <BookOpen size={18} className="text-indigo-500" />
              <h3 className="text-sm font-bold text-surface-900 dark:text-white">
                Source References & Citations
              </h3>
            </div>
            <p className="text-xs text-surface-500 dark:text-navy-400">
              Evidence provenance tracking for {reportTitle}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={citationStyle}
              disabled
              className="px-3 py-1.5 rounded-xl text-xs bg-surface-100 dark:bg-navy-800 border border-surface-200 dark:border-navy-700 text-surface-900 dark:text-white font-semibold cursor-not-allowed opacity-75"
              title="Citation style (future feature)"
            >
              <option value="apa">APA Style</option>
              <option value="ieee">IEEE Style</option>
              <option value="chicago">Chicago Style</option>
            </select>

            <motion.button
              whileTap={{ scale: 0.95 }}
              onClick={handleCopyAll}
              className="btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5"
            >
              {copiedId === "all" ? (
                <>
                  <CheckCircle size={13} className="text-emerald-500" />
                  Copied!
                </>
              ) : (
                <>
                  <Copy size={13} />
                  Copy All
                </>
              )}
            </motion.button>
          </div>
        </div>

        {/* Summary Stats */}
        <div className="grid grid-cols-3 md:grid-cols-6 gap-2">
          {Object.entries(groupedReferences).map(([type, refs]) => {
            const Icon = SOURCE_ICONS[type as SourceReference["type"]];
            return (
              <button
                key={type}
                onClick={() => setSelectedType(type === selectedType ? "all" : type as any)}
                className={`p-2 rounded-xl border-2 transition-all ${
                  selectedType === type || (selectedType === "all" && refs.length > 0)
                    ? SOURCE_COLORS[type as SourceReference["type"]] + " border-current"
                    : "bg-surface-50 dark:bg-navy-800/40 border-surface-200 dark:border-navy-700 text-surface-400"
                }`}
              >
                <Icon size={14} className="mx-auto mb-1" />
                <p className="text-xs font-bold">{refs.length}</p>
                <p className="text-[9px] opacity-75 capitalize">{type}s</p>
              </button>
            );
          })}
        </div>
      </div>

      {/* Reference List */}
      <div className="card-elevated backdrop-blur-md">
        <div className="p-4 border-b border-surface-200 dark:border-navy-700">
          <h4 className="text-xs font-bold text-surface-700 dark:text-navy-200 uppercase tracking-wide">
            {selectedType === "all" ? "All References" : `${selectedType.charAt(0).toUpperCase() + selectedType.slice(1)} References`}
            <span className="ml-2 text-indigo-600 dark:text-indigo-400">
              ({filteredReferences.length})
            </span>
          </h4>
        </div>

        <div className="divide-y divide-surface-100 dark:divide-navy-800">
          <AnimatePresence>
            {filteredReferences.map((ref, index) => {
              const Icon = SOURCE_ICONS[ref.type];
              const citation = generateCitation(ref);

              return (
                <motion.div
                  key={ref.id}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -10 }}
                  transition={{ delay: index * 0.03 }}
                  className="p-4 hover:bg-surface-50/50 dark:hover:bg-navy-800/50 transition-colors"
                >
                  <div className="flex items-start gap-3">
                    {/* Reference Number */}
                    <div className="flex-shrink-0 w-8 h-8 rounded-lg bg-indigo-500/10 flex items-center justify-center">
                      <span className="text-xs font-black font-mono text-indigo-600 dark:text-indigo-400">
                        {index + 1}
                      </span>
                    </div>

                    {/* Content */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-start justify-between gap-3 mb-2">
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 mb-1">
                            <Icon size={14} className={SOURCE_COLORS[ref.type].split(" ")[0]} />
                            <span className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${SOURCE_COLORS[ref.type]}`}>
                              {ref.type}
                            </span>
                            {ref.reference_id && (
                              <span className="text-xs font-mono text-surface-400 dark:text-navy-500">
                                #{ref.reference_id}
                              </span>
                            )}
                          </div>
                          <h5 className="text-sm font-bold text-surface-900 dark:text-white leading-tight mb-1">
                            {ref.title}
                          </h5>
                        </div>

                        <motion.button
                          whileTap={{ scale: 0.95 }}
                          onClick={() => handleCopy(ref)}
                          className="p-1.5 rounded-lg text-surface-400 hover:text-indigo-500 hover:bg-indigo-500/10 transition-colors"
                          title="Copy citation"
                        >
                          {copiedId === ref.id ? (
                            <CheckCircle size={16} className="text-emerald-500" />
                          ) : (
                            <Copy size={16} />
                          )}
                        </motion.button>
                      </div>

                      {/* Citation Text */}
                      <div className="p-2.5 rounded-lg bg-surface-50 dark:bg-navy-800/60 border border-surface-200 dark:border-navy-700 mb-2">
                        <p className="text-xs text-surface-700 dark:text-navy-200 leading-relaxed font-serif">
                          {citation}
                        </p>
                      </div>

                      {/* Metadata */}
                      <div className="flex flex-wrap items-center gap-3 text-[11px] text-surface-500 dark:text-navy-400">
                        <div className="flex items-center gap-1">
                          <Calendar size={10} />
                          <span>
                            Accessed:{" "}
                            {new Date(ref.accessed_date).toLocaleDateString("en-GB", {
                              day: "2-digit",
                              month: "short",
                              year: "numeric",
                            })}
                          </span>
                        </div>

                        {ref.metadata?.department && (
                          <>
                            <span className="text-surface-300 dark:text-navy-700">•</span>
                            <span>{ref.metadata.department}</span>
                          </>
                        )}

                        {ref.metadata?.risk_score !== undefined && (
                          <>
                            <span className="text-surface-300 dark:text-navy-700">•</span>
                            <span className="font-mono font-semibold">
                              Risk: {(ref.metadata.risk_score * 100).toFixed(1)}
                            </span>
                          </>
                        )}

                        {ref.metadata?.confidence !== undefined && (
                          <>
                            <span className="text-surface-300 dark:text-navy-700">•</span>
                            <span className="font-mono font-semibold">
                              Confidence: {(ref.metadata.confidence * 100).toFixed(0)}%
                            </span>
                          </>
                        )}

                        {/* Link to source */}
                        {ref.reference_id && (ref.type === "tender" || ref.type === "vendor") && (
                          <Link
                            to={`/${ref.type}s/${ref.reference_id}`}
                            className="flex items-center gap-1 text-indigo-600 dark:text-indigo-400 hover:underline font-semibold ml-auto"
                          >
                            View Source
                            <ExternalLink size={10} />
                          </Link>
                        )}

                        {ref.url && !ref.reference_id && (
                          <a
                            href={ref.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="flex items-center gap-1 text-indigo-600 dark:text-indigo-400 hover:underline font-semibold ml-auto"
                          >
                            External Link
                            <ExternalLink size={10} />
                          </a>
                        )}
                      </div>
                    </div>
                  </div>
                </motion.div>
              );
            })}
          </AnimatePresence>
        </div>
      </div>

      {/* Citation Guidelines */}
      <div className="p-4 rounded-xl bg-indigo-500/5 border border-indigo-500/20 text-xs text-surface-700 dark:text-navy-200">
        <div className="flex items-start gap-2">
          <Hash size={16} className="text-indigo-600 dark:text-indigo-400 flex-shrink-0 mt-0.5" />
          <div>
            <strong className="text-indigo-600 dark:text-indigo-400">Citation Guidelines:</strong>
            <p className="mt-1">
              All evidence sources are automatically tracked with timestamps, provenance metadata, and 
              unique identifiers. Citations follow {citationStyle.toUpperCase()} format and include 
              access dates for audit trail integrity. Internal references link directly to source records 
              within the TenderGuard AI system for verification.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
