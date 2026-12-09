import { motion } from "framer-motion";
import {
  FileText, User, AlertTriangle, CheckCircle2, XCircle,
  Clock, Flag, MessageSquare, Scale, TrendingUp, Users, Calendar
} from "lucide-react";

export interface TimelineEvent {
  id: string | number;
  timestamp: string;
  type: "bid_submission" | "risk_assessment" | "status_change" | "note_added" | "relationship_detected" | "award" | "investigation" | "evidence";
  actor: string;
  title: string;
  description: string;
  metadata?: Record<string, any>;
  severity?: "low" | "medium" | "high" | "critical";
}

interface EvidenceTimelineProps {
  events: TimelineEvent[];
  loading?: boolean;
}

const EVENT_CONFIG: Record<TimelineEvent["type"], {
  icon: any;
  color: string;
  bgColor: string;
  borderColor: string;
  label: string;
}> = {
  bid_submission: {
    icon: FileText,
    color: "text-blue-600 dark:text-blue-400",
    bgColor: "bg-blue-500/10",
    borderColor: "border-blue-500/30",
    label: "Bid Submitted",
  },
  risk_assessment: {
    icon: AlertTriangle,
    color: "text-amber-600 dark:text-amber-400",
    bgColor: "bg-amber-500/10",
    borderColor: "border-amber-500/30",
    label: "Risk Scored",
  },
  status_change: {
    icon: Flag,
    color: "text-purple-600 dark:text-purple-400",
    bgColor: "bg-purple-500/10",
    borderColor: "border-purple-500/30",
    label: "Status Changed",
  },
  note_added: {
    icon: MessageSquare,
    color: "text-indigo-600 dark:text-indigo-400",
    bgColor: "bg-indigo-500/10",
    borderColor: "border-indigo-500/30",
    label: "Note Added",
  },
  relationship_detected: {
    icon: Users,
    color: "text-rose-600 dark:text-rose-400",
    bgColor: "bg-rose-500/10",
    borderColor: "border-rose-500/30",
    label: "Relationship Detected",
  },
  award: {
    icon: CheckCircle2,
    color: "text-emerald-600 dark:text-emerald-400",
    bgColor: "bg-emerald-500/10",
    borderColor: "border-emerald-500/30",
    label: "Tender Awarded",
  },
  investigation: {
    icon: Scale,
    color: "text-orange-600 dark:text-orange-400",
    bgColor: "bg-orange-500/10",
    borderColor: "border-orange-500/30",
    label: "Investigation Action",
  },
  evidence: {
    icon: TrendingUp,
    color: "text-cyan-600 dark:text-cyan-400",
    bgColor: "bg-cyan-500/10",
    borderColor: "border-cyan-500/30",
    label: "Evidence Logged",
  },
};

const SEVERITY_BADGE: Record<string, string> = {
  low: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30",
  medium: "bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30",
  high: "bg-orange-500/15 text-orange-600 dark:text-orange-400 border-orange-500/30",
  critical: "bg-rose-500/15 text-rose-600 dark:text-rose-400 border-rose-500/30",
};

export default function EvidenceTimeline({ events, loading }: EvidenceTimelineProps) {
  if (loading) {
    return (
      <div className="space-y-4">
        {[1, 2, 3, 4].map(i => (
          <div key={i} className="flex gap-4">
            <div className="w-10 h-10 rounded-full bg-surface-200 dark:bg-navy-800 animate-pulse" />
            <div className="flex-1 space-y-2">
              <div className="h-4 w-1/3 bg-surface-200 dark:bg-navy-800 rounded animate-pulse" />
              <div className="h-3 w-full bg-surface-200 dark:bg-navy-800 rounded animate-pulse" />
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (events.length === 0) {
    return (
      <div className="text-center py-12">
        <Clock size={40} className="mx-auto text-surface-300 dark:text-navy-700 mb-3" />
        <p className="text-sm text-surface-500 dark:text-navy-400">
          No timeline events recorded yet.
        </p>
        <p className="text-xs text-surface-400 dark:text-navy-500 mt-1">
          Events will appear here as the investigation progresses.
        </p>
      </div>
    );
  }

  // Sort events by timestamp (most recent first)
  const sortedEvents = [...events].sort((a, b) => 
    new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
  );

  return (
    <div className="relative">
      {/* Vertical timeline line */}
      <div className="absolute left-5 top-0 bottom-0 w-0.5 bg-gradient-to-b from-indigo-500/20 via-purple-500/20 to-transparent" />

      <div className="space-y-6">
        {sortedEvents.map((event, index) => {
          const config = EVENT_CONFIG[event.type];
          const Icon = config.icon;
          const isFirst = index === 0;

          return (
            <motion.div
              key={event.id}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: index * 0.05, duration: 0.3 }}
              className="relative flex gap-4 group"
            >
              {/* Icon circle */}
              <div className="relative z-10 flex-shrink-0">
                <div
                  className={`w-10 h-10 rounded-full border-2 ${config.borderColor} ${config.bgColor} flex items-center justify-center transition-transform group-hover:scale-110 ${
                    isFirst ? "ring-4 ring-indigo-500/20 shadow-lg" : ""
                  }`}
                >
                  <Icon size={18} className={config.color} />
                </div>
              </div>

              {/* Content card */}
              <div className="flex-1 pb-2">
                <div
                  className={`rounded-xl border p-4 transition-all group-hover:border-indigo-500/50 group-hover:shadow-md ${
                    isFirst
                      ? "bg-indigo-500/5 border-indigo-500/30 dark:bg-indigo-950/20"
                      : "bg-surface-50/80 dark:bg-navy-800/40 border-surface-200 dark:border-navy-700"
                  }`}
                >
                  {/* Header */}
                  <div className="flex items-start justify-between gap-3 mb-2">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap mb-1">
                        <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-surface-200/60 dark:bg-navy-700 text-surface-700 dark:text-navy-200">
                          {config.label}
                        </span>
                        {event.severity && (
                          <span
                            className={`text-[10px] font-bold px-1.5 py-0.5 rounded border uppercase tracking-wide ${
                              SEVERITY_BADGE[event.severity]
                            }`}
                          >
                            {event.severity}
                          </span>
                        )}
                        {isFirst && (
                          <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 border border-indigo-500/30 uppercase tracking-wide animate-pulse">
                            Latest
                          </span>
                        )}
                      </div>
                      <h4 className="text-sm font-bold text-surface-900 dark:text-white leading-snug">
                        {event.title}
                      </h4>
                    </div>

                    {/* Timestamp */}
                    <div className="text-right flex-shrink-0">
                      <div className="text-[10px] font-bold text-surface-500 dark:text-navy-400 uppercase tracking-wider flex items-center gap-1 justify-end">
                        <Calendar size={10} />
                        {new Date(event.timestamp).toLocaleDateString("en-GB", {
                          day: "2-digit",
                          month: "short",
                          year: "numeric",
                        })}
                      </div>
                      <div className="text-[11px] font-mono text-surface-400 dark:text-navy-500 mt-0.5">
                        {new Date(event.timestamp).toLocaleTimeString("en-GB", {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </div>
                    </div>
                  </div>

                  {/* Description */}
                  <p className="text-xs text-surface-600 dark:text-navy-300 leading-relaxed mb-2">
                    {event.description}
                  </p>

                  {/* Actor */}
                  <div className="flex items-center gap-1.5 text-[11px] text-surface-500 dark:text-navy-400">
                    <User size={11} />
                    <span className="font-semibold text-indigo-600 dark:text-indigo-400">
                      {event.actor}
                    </span>
                  </div>

                  {/* Metadata tags */}
                  {event.metadata && Object.keys(event.metadata).length > 0 && (
                    <div className="mt-3 pt-3 border-t border-surface-200/60 dark:border-navy-700/60 flex flex-wrap gap-2">
                      {Object.entries(event.metadata).map(([key, value]) => (
                        <div
                          key={key}
                          className="text-[10px] px-2 py-0.5 rounded bg-surface-100 dark:bg-navy-900 text-surface-600 dark:text-navy-300 font-mono"
                        >
                          <span className="font-bold text-surface-500 dark:text-navy-400">
                            {key}:
                          </span>{" "}
                          {String(value)}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </motion.div>
          );
        })}
      </div>

      {/* Timeline end marker */}
      <div className="relative flex gap-4 mt-4">
        <div className="w-10 h-10 flex items-center justify-center">
          <div className="w-3 h-3 rounded-full bg-surface-300 dark:bg-navy-700 border-2 border-surface-200 dark:border-navy-800" />
        </div>
        <p className="text-xs italic text-surface-400 dark:text-navy-500 pt-2">
          Timeline initialized — {new Date(sortedEvents[sortedEvents.length - 1]?.timestamp).toLocaleDateString("en-GB")}
        </p>
      </div>
    </div>
  );
}
