import { ReactNode, useState } from "react";
import { motion } from "framer-motion";

export interface Tab {
  id: string;
  label: string;
  icon?: ReactNode;
  badge?: string | number;
  content: ReactNode;
}

interface TabsProps {
  tabs: Tab[];
  defaultTab?: string;
  onChange?: (tabId: string) => void;
}

export default function Tabs({ tabs, defaultTab, onChange }: TabsProps) {
  const [activeTab, setActiveTab] = useState(defaultTab || tabs[0]?.id);

  const handleTabChange = (tabId: string) => {
    setActiveTab(tabId);
    onChange?.(tabId);
  };

  const activeTabContent = tabs.find(t => t.id === activeTab)?.content;

  return (
    <div className="space-y-4">
      {/* Tab buttons */}
      <div className="flex flex-wrap items-center gap-2 border-b border-surface-200 dark:border-navy-800 pb-1">
        {tabs.map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => handleTabChange(tab.id)}
              className={`relative px-4 py-2.5 rounded-t-xl text-sm font-semibold transition-all flex items-center gap-2 ${
                isActive
                  ? "bg-surface-50 dark:bg-navy-800/60 text-indigo-600 dark:text-indigo-400 border-t border-l border-r border-surface-200 dark:border-navy-700"
                  : "text-surface-600 dark:text-navy-400 hover:text-surface-900 dark:hover:text-navy-100 hover:bg-surface-50/50 dark:hover:bg-navy-800/30"
              }`}
            >
              {tab.icon && <span className="flex-shrink-0">{tab.icon}</span>}
              <span>{tab.label}</span>
              {tab.badge !== undefined && (
                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                  isActive
                    ? "bg-indigo-500/15 text-indigo-600 dark:text-indigo-400"
                    : "bg-surface-200 dark:bg-navy-700 text-surface-600 dark:text-navy-300"
                }`}>
                  {tab.badge}
                </span>
              )}
              {isActive && (
                <motion.div
                  layoutId="activeTab"
                  className="absolute bottom-0 left-0 right-0 h-0.5 bg-indigo-600 dark:bg-indigo-400"
                  transition={{ type: "spring", stiffness: 500, damping: 30 }}
                />
              )}
            </button>
          );
        })}
      </div>

      {/* Tab content */}
      <motion.div
        key={activeTab}
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -10 }}
        transition={{ duration: 0.2 }}
      >
        {activeTabContent}
      </motion.div>
    </div>
  );
}
