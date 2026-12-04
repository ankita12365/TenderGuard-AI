/**
 * Skeleton loaders — one per page layout so loading→loaded doesn't jump.
 * Uses the CSS "skeleton" class (animated shimmer) from index.css.
 */
import clsx from "clsx";

function Bone({ className }: { className?: string }) {
  return <div className={clsx("skeleton rounded-xl", className)} />;
}

function CardSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="card-elevated space-y-3">
      <Bone className="h-4 w-1/3" />
      {Array.from({ length: rows }).map((_, i) => (
        <Bone key={i} className={`h-3 ${i % 2 === 0 ? "w-full" : "w-5/6"}`} />
      ))}
    </div>
  );
}

function KPISkeleton() {
  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      {Array.from({ length: 4 }).map((_, i) => (
        <div key={i} className="card space-y-3">
          <Bone className="h-3 w-1/2" />
          <Bone className="h-8 w-1/2" />
          <Bone className="h-2 w-2/3" />
        </div>
      ))}
    </div>
  );
}

function TableSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div className="card-elevated p-0 overflow-hidden">
      <div className="px-5 py-3 border-b border-surface-100 dark:border-navy-700">
        <Bone className="h-4 w-1/4" />
      </div>
      <div className="divide-y divide-surface-50 dark:divide-navy-700/50">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="flex items-center gap-4 px-5 py-3.5">
            <Bone className="h-3 w-8 flex-shrink-0" />
            <Bone className="h-3 flex-1" />
            <Bone className="h-3 w-20 flex-shrink-0" />
            <Bone className="h-5 w-16 rounded-full flex-shrink-0" />
          </div>
        ))}
      </div>
    </div>
  );
}

function DetailSkeleton() {
  return (
    <div className="space-y-6">
      <Bone className="h-6 w-2/3" />
      <Bone className="h-4 w-1/3" />
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-5">
          <CardSkeleton rows={5} />
          <CardSkeleton rows={4} />
        </div>
        <div className="space-y-5">
          <div className="card-elevated flex flex-col items-center gap-3 py-8">
            <Bone className="w-40 h-40 rounded-full" />
            <Bone className="h-4 w-24" />
          </div>
          <CardSkeleton rows={3} />
        </div>
      </div>
    </div>
  );
}

type Preset = "dashboard" | "table" | "detail" | "card";

interface Props { preset?: Preset; }

export default function SkeletonLoader({ preset = "dashboard" }: Props) {
  if (preset === "table")   return <div className="space-y-5"><Bone className="h-7 w-1/4" /><TableSkeleton /></div>;
  if (preset === "detail")  return <DetailSkeleton />;
  if (preset === "card")    return <CardSkeleton />;
  return (
    <div className="space-y-7">
      <Bone className="h-7 w-1/3" />
      <KPISkeleton />
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <CardSkeleton rows={4} />
        <CardSkeleton rows={4} />
      </div>
      <TableSkeleton rows={5} />
    </div>
  );
}
