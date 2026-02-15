"use client";

interface Props {
  count: number;
}

export default function BreakingBanner({ count }: Props) {
  if (count === 0) return null;

  return (
    <div className="bg-red-50 border border-red-200 rounded-lg px-4 py-3 flex items-center gap-3">
      <span className="flex h-3 w-3 relative">
        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75" />
        <span className="relative inline-flex rounded-full h-3 w-3 bg-red-500" />
      </span>
      <span className="text-sm font-semibold text-red-700">
        {count} Breaking {count === 1 ? "Story" : "Stories"}
      </span>
    </div>
  );
}
