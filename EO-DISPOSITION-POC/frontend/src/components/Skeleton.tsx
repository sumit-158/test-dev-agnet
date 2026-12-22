interface SkeletonProps {
  rows: number;
}

/** Grey bars in the place of content that is still loading. */
export function Skeleton({ rows }: SkeletonProps) {
  return (
    <div role="status" aria-label="Loading" className="space-y-3">
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="h-4 rounded-lg bg-asm-line motion-safe:animate-pulse" />
      ))}
    </div>
  );
}
