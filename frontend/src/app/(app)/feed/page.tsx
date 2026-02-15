"use client";

import { useState } from "react";
import { useArticles } from "@/hooks/useArticles";
import type { ArticleFilters } from "@/lib/types";
import StatsBar from "@/components/feed/StatsBar";
import FilterBar from "@/components/feed/FilterBar";
import ArticleList from "@/components/feed/ArticleList";

export default function FeedPage() {
  const [filters, setFilters] = useState<ArticleFilters>({
    sort_by: "score",
    sort_order: "desc",
    per_page: 30,
    page: 1,
  });

  const { articles, total, page, pages, isLoading, mutate } = useArticles(filters);

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">AI News Feed</h1>
          <p className="text-sm text-gray-500 mt-0.5">
            Curated and scored for AI Product Managers
          </p>
        </div>
      </div>

      <StatsBar />
      <FilterBar filters={filters} onChange={setFilters} />
      <ArticleList
        articles={articles}
        isLoading={isLoading}
        page={page}
        pages={pages}
        total={total}
        onPageChange={(p) => setFilters({ ...filters, page: p })}
        onRefresh={() => mutate()}
      />
    </div>
  );
}
