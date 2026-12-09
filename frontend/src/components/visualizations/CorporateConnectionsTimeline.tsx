import { motion } from "framer-motion";
import {
  Building2, Users, MapPin, Calendar, GitBranch,
  TrendingUp, AlertCircle, CheckCircle, Link2, User
} from "lucide-react";

export interface CorporateEvent {
  id: string | number;
  timestamp: string;
  event_type: "parent_company_change" | "subsidiary_added" | "ubo_change" | "address_change" | "registration_change" | "director_change";
  title: string;
  description: string;
  details?: {
    old_value?: string;
    new_value?: string;
    entity_name?: string;
    ownership_pct?: number;
    relationship_type?: string;
  };
  severity?: "high" | "medium" | "low";
}

interface CorporateConnectionsTimelineProps {
  vendorId: number;
  vendorName: string;
  events: CorporateEvent[];
  currentParent?: string;
  currentUBO?: string;
  currentAddress?: string;
  subsidiaries?: Array<{ name: string; ownership_pct: number }>;
  loading?: boolean;
}

const EVENT_CONFIG: Record<CorporateEvent["event_type"], {
  icon: any;
  color: string;
  bgColor: string;
  borderColor: string;
  label: string;
}> = {
  parent_company_change: {
    icon: Building2,
    color: "text-purple-600 dark:text-purple-400",
    bgColor: "bg-purple-500/10",
    borderColor: "border-purple-500/30",
    label: "Parent Company",
  },
  subsidiary_added: {
    icon: GitBranch,
    color: "text-blue-600 dark:text-blue-400",
    bgColor: "bg-blue-500/10",
    borderColor: "border-blue-500/30",
    label: "Subsidiary",
  },
  ubo_change: {
    icon: User,
    color: "text-rose-600 dark:text-rose-400",
    bgColor: "bg-rose-500/10",
    borderColor: "border-rose-500/30",
    label: "Beneficial Owner",
  },
  address_change: {
    icon: MapPin,
    color: "text-amber-600 dark:text-amber-400",
    bgColor: "bg-amber-500/10",
    borderColor: "border-amber-500/30",
    label: "Address Change",
  },
  registration_change: {
    icon: CheckCircle,
    color: "text-emerald-600 dark:text-emerald-400",
    bgColor: "bg-emerald-500/10",
    borderColor: "border-emerald-500/30",
    label: "Registration",
  },
  director_change: {
    icon: Users,
    color: "text-indigo-600 dark:text-indigo-400",
    bgColor: "bg-indigo-500/10",
    borderColor: "border-indigo-500/30",
    label: "Directors",
  },
};

const SEVERITY_BADGE: Record<string, string> = {
  high: "bg-rose-500/15 text-rose-600 dark:text-rose-400 border-rose-500/30",
  medium: "bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30",
  low: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30",
};

export default function CorporateConnectionsTimeline({
  vendorId,
  vendorName,
  events,
  currentParent,
  currentUBO,
  currentAddress,
  subsidiaries,
  loading,
}: CorporateConnectionsTimelineProps) {
  if (loading) {
    return (
      <div className="space-y-4">
        {[1, 2, 3].map(i => (
          <div key={i} className="flex gap-4">
            <div className="w-12 h-12 rounded-full bg-surface-200 dark:bg-navy-800 animate-pulse" />
            <div className="flex-1 space-y-2">
              <div className="h-4 w-1/3 bg-surface-200 dark:bg-navy-800 rounded animate-pulse" />
              <div className="h-3 w-full bg-surface-200 dark:bg-navy-800 rounded animate-pulse" />
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (events.length === 0 && !currentParent && !currentUBO && !subsidiaries?.length) {
    return (
      <div className="card-elevated text-center py-12">
        <Building2 size={40} className="mx-auto text-surface-300 dark:text-navy-700 mb-3" />
        <p className="text-sm text-surface-600 dark:text-navy-400">
          No corporate structure or ownership history available.
        </p>
        <p className="text-xs text-surface-400 dark:text-navy-500 mt-1">
          Corporate registry data will appear here when available.
        </p>
      </div>
    );
  }

  // Sort events chronologically (most recent first)
  const sortedEvents = [...events].sort((a, b) =>
    new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
  );

  return (
    <div className="space-y-6">
      {/* Current Corporate Structure Summary */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Parent Company */}
        {currentParent && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="card-elevated p-4"
          >
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-lg bg-purple-500/10 flex items-center justify-center flex-shrink-0">
                <Building2 size={18} className="text-purple-500" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
                  Parent Company
                </p>
                <p className="text-sm font-bold text-surface-900 dark:text-white leading-tight">
                  {currentParent}
                </p>
              </div>
            </div>
          </motion.div>
        )}

        {/* Ultimate Beneficial Owner */}
        {currentUBO && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.05 }}
            className="card-elevated p-4"
          >
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-lg bg-rose-500/10 flex items-center justify-center flex-shrink-0">
                <User size={18} className="text-rose-500" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
                  Ultimate Beneficial Owner (UBO)
                </p>
                <p className="text-sm font-bold text-surface-900 dark:text-white leading-tight">
                  {currentUBO}
                </p>
              </div>
            </div>
          </motion.div>
        )}

        {/* Current Address */}
        {currentAddress && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="card-elevated p-4"
          >
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-lg bg-amber-500/10 flex items-center justify-center flex-shrink-0">
                <MapPin size={18} className="text-amber-500" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-1">
                  Registered Address
                </p>
                <p className="text-xs text-surface-700 dark:text-navy-200 leading-relaxed">
                  {currentAddress}
                </p>
              </div>
            </div>
          </motion.div>
        )}

        {/* Subsidiaries */}
        {subsidiaries && subsidiaries.length > 0 && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.15 }}
            className="card-elevated p-4"
          >
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-lg bg-blue-500/10 flex items-center justify-center flex-shrink-0">
                <GitBranch size={18} className="text-blue-500" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs text-surface-500 dark:text-navy-400 uppercase font-semibold mb-2">
                  Subsidiaries ({subsidiaries.length})
                </p>
                <div className="space-y-1.5">
                  {subsidiaries.slice(0, 3).map((sub, idx) => (
                    <div key={idx} className="flex items-center justify-between gap-2 text-xs">
                      <span className="text-surface-700 dark:text-navy-200 truncate">
                        {sub.name}
                      </span>
                      <span className="font-mono font-semibold text-blue-600 dark:text-blue-400 flex-shrink-0">
                        {sub.ownership_pct}%
                      </span>
                    </div>
                  ))}
                  {subsidiaries.length > 3 && (
                    <p className="text-[10px] text-surface-400 dark:text-navy-500 italic">
                      +{subsidiaries.length - 3} more
                    </p>
                  )}
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </div>

      {/* Timeline Events */}
      {events.length > 0 && (
        <div className="card-elevated p-6">
          <div className="mb-6">
            <h3 className="text-sm font-bold text-surface-900 dark:text-white flex items-center gap-2">
              <Calendar size={16} className="text-indigo-500" />
              Corporate History Timeline
            </h3>
            <p className="text-xs text-surface-500 dark:text-navy-400 mt-1">
              Chronological record of ownership, structure, and registration changes
            </p>
          </div>

          <div className="relative">
            {/* Vertical timeline line */}
            <div className="absolute left-6 top-0 bottom-0 w-0.5 bg-gradient-to-b from-indigo-500/30 via-purple-500/20 to-transparent" />

            <div className="space-y-5">
              {sortedEvents.map((event, index) => {
                const config = EVENT_CONFIG[event.event_type];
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
                        className={`w-12 h-12 rounded-full border-2 ${config.borderColor} ${config.bgColor} flex items-center justify-center transition-transform group-hover:scale-110 ${
                          isFirst ? "ring-4 ring-indigo-500/20 shadow-lg" : ""
                        }`}
                      >
                        <Icon size={20} className={config.color} />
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
                            <div className="flex items-center gap-2 flex-wrap mb-1.5">
                              <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-surface-200/60 dark:bg-navy-700 text-surface-700 dark:text-navy-200">
                                {config.label}
                              </span>
                              {event.severity && (
                                <span
                                  className={`text-[10px] font-bold px-1.5 py-0.5 rounded border uppercase tracking-wide ${
                                    SEVERITY_BADGE[event.severity]
                                  }`}
                                >
                                  {event.severity} priority
                                </span>
                              )}
                              {isFirst && (
                                <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 border border-indigo-500/30 uppercase tracking-wide">
                                  Most Recent
                                </span>
                              )}
                            </div>
                            <h4 className="text-sm font-bold text-surface-900 dark:text-white leading-snug">
                              {event.title}
                            </h4>
                          </div>

                          {/* Date */}
                          <div className="text-right flex-shrink-0">
                            <div className="text-[10px] font-bold text-surface-500 dark:text-navy-400 uppercase tracking-wider">
                              {new Date(event.timestamp).toLocaleDateString("en-GB", {
                                day: "2-digit",
                                month: "short",
                                year: "numeric",
                              })}
                            </div>
                          </div>
                        </div>

                        {/* Description */}
                        <p className="text-xs text-surface-600 dark:text-navy-300 leading-relaxed mb-2">
                          {event.description}
                        </p>

                        {/* Change Details */}
                        {event.details && (
                          <div className="mt-3 pt-3 border-t border-surface-200/60 dark:border-navy-700/60 space-y-2">
                            {event.details.old_value && event.details.new_value && (
                              <div className="flex items-center gap-2 text-xs">
                                <span className="px-2 py-1 rounded bg-rose-500/10 text-rose-600 dark:text-rose-400 font-mono line-through">
                                  {event.details.old_value}
                                </span>
                                <span className="text-surface-400 dark:text-navy-500">→</span>
                                <span className="px-2 py-1 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 font-mono font-semibold">
                                  {event.details.new_value}
                                </span>
                              </div>
                            )}
                            {event.details.entity_name && (
                              <div className="flex items-center gap-2 text-xs">
                                <span className="text-surface-500 dark:text-navy-400">Entity:</span>
                                <span className="font-semibold text-surface-900 dark:text-white">
                                  {event.details.entity_name}
                                </span>
                              </div>
                            )}
                            {event.details.ownership_pct !== undefined && (
                              <div className="flex items-center gap-2 text-xs">
                                <span className="text-surface-500 dark:text-navy-400">Ownership:</span>
                                <span className="font-mono font-semibold text-indigo-600 dark:text-indigo-400">
                                  {event.details.ownership_pct}%
                                </span>
                              </div>
                            )}
                            {event.details.relationship_type && (
                              <div className="flex items-center gap-2 text-xs">
                                <Link2 size={11} className="text-surface-400" />
                                <span className="text-surface-600 dark:text-navy-300">
                                  {event.details.relationship_type}
                                </span>
                              </div>
                            )}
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
              <div className="w-12 h-12 flex items-center justify-center">
                <div className="w-3 h-3 rounded-full bg-surface-300 dark:bg-navy-700 border-2 border-surface-200 dark:border-navy-800" />
              </div>
              <p className="text-xs italic text-surface-400 dark:text-navy-500 pt-3">
                Entity established — {new Date(sortedEvents[sortedEvents.length - 1]?.timestamp).toLocaleDateString("en-GB")}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Investigation Guidance */}
      <div className="p-4 rounded-xl bg-amber-500/5 border border-amber-500/20 text-xs text-surface-700 dark:text-navy-200">
        <div className="flex items-start gap-2">
          <AlertCircle size={16} className="text-amber-600 dark:text-amber-400 flex-shrink-0 mt-0.5" />
          <div>
            <strong className="text-amber-600 dark:text-amber-400">Investigation Guidance:</strong>
            <p className="mt-1">
              Frequent changes in corporate structure, beneficial ownership, or registered addresses may indicate shell company activity, 
              nominee arrangements, or attempts to obscure true ownership. Cross-reference with tender award dates and vendor relationships.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
