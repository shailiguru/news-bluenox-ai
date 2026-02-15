"use client";

import { useScoringStats } from "@/hooks/useScoring";

export default function StatsBar() {
  const { stats, isLoading } = useScoringStats();

  const cards = [
    {
      label: "Total Articles",
      value: stats?.total_articles ?? 0,
      sub: `${stats?.scored_articles ?? 0} scored`,
    },
    {
      label: "Breaking Now",
      value: stats?.breaking_articles ?? 0,
      sub: "last 6 hours",
      highlight: (stats?.breaking_articles ?? 0) > 0,
    },
    {
      label: "Avg Score",
      value: stats?.average_score ?? 0,
      sub: "across all scored",
    },
    {
      label: "High Relevance",
      value: stats?.distribution?.high_70_plus ?? 0,
      sub: "score 70+",
    },
  ];

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      {cards.map((card) => (
        <div
          key={card.label}
          className="bg-white rounded-lg border border-gray-200 p-4"
        >
          {isLoading ? (
            <div className="animate-pulse space-y-2">
              <div className="h-3 w-20 bg-gray-200 rounded" />
              <div className="h-7 w-16 bg-gray-200 rounded" />
            </div>
          ) : (
            <>
              <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">
                {card.label}
              </p>
              <p
                className={`text-2xl font-bold mt-1 ${
                  card.highlight ? "text-red-600" : "text-gray-900"
                }`}
              >
                {typeof card.value === "number" && card.label === "Avg Score"
                  ? card.value.toFixed(1)
                  : card.value}
              </p>
              <p className="text-xs text-gray-400 mt-0.5">{card.sub}</p>
            </>
          )}
        </div>
      ))}
    </div>
  );
}
