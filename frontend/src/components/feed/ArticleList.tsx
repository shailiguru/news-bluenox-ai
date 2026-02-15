"use client";

import type { Article } from "@/lib/types";
import ArticleCard from "./ArticleCard";

interface Props {
  articles: Article[];
  isLoading: boolean;
  page: number;
  pages: number;
  total: number;
  onPageChange: (page: number) => void;
  onRefresh?: () => void;
}

export default function ArticleList({
  articles,
  isLoading,
  page,
  pages,
  total,
  onPageChange,
  onRefresh,
}: Props) {
  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 5 }).map((_, i) => (
          <div
            key={i}
            className="bg-white rounded-lg border border-gray-200 p-4 animate-pulse"
          >
            <div className="h-4 bg-gray-200 rounded w-3/4 mb-2" />
            <div className="h-3 bg-gray-200 rounded w-1/2 mb-3" />
            <div className="h-3 bg-gray-200 rounded w-full" />
          </div>
        ))}
      </div>
    );
  }

  if (articles.length === 0) {
    return (
      <div className="bg-white rounded-lg border border-gray-200 p-8 text-center">
        <p className="text-gray-500">No articles found matching your filters.</p>
      </div>
    );
  }

  return (
    <div>
      <div className="space-y-3">
        {articles.map((article) => (
          <ArticleCard key={article.id} article={article} onSummarized={onRefresh} />
        ))}
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between mt-4 bg-white rounded-lg border border-gray-200 px-4 py-3">
        <p className="text-sm text-gray-500">
          Showing {(page - 1) * 30 + 1}
          {" - "}
          {Math.min(page * 30, total)} of {total} articles
        </p>
        <div className="flex gap-2">
          <button
            onClick={() => onPageChange(page - 1)}
            disabled={page <= 1}
            className="px-3 py-1.5 text-sm border border-gray-300 rounded-md disabled:opacity-40 hover:bg-gray-50"
          >
            Previous
          </button>
          <span className="px-3 py-1.5 text-sm text-gray-600">
            {page} / {pages}
          </span>
          <button
            onClick={() => onPageChange(page + 1)}
            disabled={page >= pages}
            className="px-3 py-1.5 text-sm border border-gray-300 rounded-md disabled:opacity-40 hover:bg-gray-50"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}
