"use client";

import useSWR from "swr";
import { getBreakingNews } from "@/lib/api";
import type { BreakingResponse } from "@/lib/types";
import BreakingBanner from "@/components/breaking/BreakingBanner";
import ArticleCard from "@/components/feed/ArticleCard";

export default function BreakingPage() {
  const { data, isLoading } = useSWR<BreakingResponse>(
    "/api/articles/breaking",
    getBreakingNews,
    { revalidateOnFocus: false, refreshInterval: 60000 } // Auto-refresh every 60s
  );

  const articles = data?.breaking ?? [];

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-4">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Breaking News</h1>
        <p className="text-sm text-gray-500 mt-0.5">
          High-impact stories from the last 6 hours
        </p>
      </div>

      <BreakingBanner count={articles.length} />

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <div
              key={i}
              className="bg-white rounded-lg border border-gray-200 p-4 animate-pulse"
            >
              <div className="h-4 bg-gray-200 rounded w-3/4 mb-2" />
              <div className="h-3 bg-gray-200 rounded w-1/2" />
            </div>
          ))}
        </div>
      ) : articles.length === 0 ? (
        <div className="bg-white rounded-lg border border-gray-200 p-8 text-center">
          <p className="text-gray-500 text-lg">No breaking news right now</p>
          <p className="text-gray-400 text-sm mt-1">
            Breaking stories will appear here when detected (3+ Tier 1 sources,
            primary announcements, or AI-flagged)
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {articles.map((article) => (
            <ArticleCard key={article.id} article={article} />
          ))}
        </div>
      )}
    </div>
  );
}
