"use client";

import { use } from "react";
import Link from "next/link";
import useSWR from "swr";
import { getArticle } from "@/lib/api";
import type { Article } from "@/lib/types";
import {
  scoreBadgeColor,
  impactBadgeColor,
  tierBadge,
  formatDate,
} from "@/lib/utils";
import ScoreBreakdown from "@/components/article/ScoreBreakdown";

export default function ArticleDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const articleId = parseInt(id, 10);

  const { data: article, isLoading, error } = useSWR<Article>(
    `/api/articles/${articleId}`,
    () => getArticle(articleId),
    { revalidateOnFocus: false }
  );

  if (isLoading) {
    return (
      <div className="p-6 max-w-3xl mx-auto">
        <div className="animate-pulse space-y-4">
          <div className="h-6 bg-gray-200 rounded w-3/4" />
          <div className="h-4 bg-gray-200 rounded w-1/2" />
          <div className="h-32 bg-gray-200 rounded" />
        </div>
      </div>
    );
  }

  if (error || !article) {
    return (
      <div className="p-6 max-w-3xl mx-auto">
        <p className="text-red-500">Failed to load article.</p>
        <Link
          href="/feed"
          className="text-blue-600 hover:text-blue-800 text-sm mt-2 inline-block"
        >
          &larr; Back to feed
        </Link>
      </div>
    );
  }

  const headline = article.ai_headline || article.title;
  const tier = tierBadge(article.source_tier);
  const impact = impactBadgeColor(article.impact_level);
  const scoreBadge = scoreBadgeColor(article.relevance_score);

  return (
    <div className="p-6 max-w-3xl mx-auto space-y-5">
      {/* Back link */}
      <Link
        href="/feed"
        className="text-sm text-gray-500 hover:text-gray-700"
      >
        &larr; Back to feed
      </Link>

      {/* Breaking badge */}
      {article.is_breaking && (
        <div className="bg-red-50 border border-red-200 rounded-lg px-4 py-2">
          <span className="text-sm font-bold text-red-700">
            BREAKING NEWS
          </span>
        </div>
      )}

      {/* Header */}
      <div>
        <h1 className="text-xl font-bold text-gray-900 leading-tight">
          {headline}
        </h1>
        <div className="flex items-center gap-3 mt-3 flex-wrap">
          <span className={`inline-block px-2 py-0.5 text-xs font-bold rounded ${tier.className}`}>
            {tier.label}
          </span>
          <span className="text-sm text-gray-600">
            {article.source_name}
          </span>
          {article.impact_level && (
            <span className={`inline-block px-2 py-0.5 text-xs font-medium rounded-full ${impact}`}>
              {article.impact_level}
            </span>
          )}
          <span className={`inline-block px-3 py-0.5 text-sm font-bold rounded-full ${scoreBadge}`}>
            Score: {article.relevance_score !== null ? Math.round(article.relevance_score) : "--"}
          </span>
          <span className="text-sm text-gray-400">
            {formatDate(article.published_at || article.scraped_at)}
          </span>
        </div>
      </div>

      {/* Summary + Key Takeaway */}
      {article.summary && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 space-y-3">
          <div>
            <p className="text-xs font-semibold text-blue-700 uppercase tracking-wide mb-1">
              Summary
            </p>
            <p className="text-sm text-gray-800">{article.summary}</p>
          </div>
          {article.ai_key_takeaway && (
            <div>
              <p className="text-xs font-semibold text-blue-700 uppercase tracking-wide mb-1">
                Key Takeaway for AI PMs
              </p>
              <p className="text-sm text-gray-800 font-medium">
                {article.ai_key_takeaway}
              </p>
            </div>
          )}
        </div>
      )}

      {/* Topics */}
      {article.topics && article.topics.length > 0 && (
        <div className="flex gap-2 flex-wrap">
          {article.topics.map((topic) => (
            <Link
              key={topic}
              href={`/feed?topic=${encodeURIComponent(topic)}`}
              className="inline-block px-3 py-1 text-xs bg-gray-100 text-gray-700 rounded-full hover:bg-gray-200 transition-colors"
            >
              {topic}
            </Link>
          ))}
        </div>
      )}

      {/* Score Breakdown */}
      {article.score_breakdown && article.relevance_score !== null && (
        <ScoreBreakdown
          breakdown={article.score_breakdown}
          totalScore={article.relevance_score}
        />
      )}

      {/* Original link */}
      <div className="pt-2">
        <a
          href={article.url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 transition-colors"
        >
          Read Original Article &rarr;
        </a>
      </div>

      {/* Original title if different from ai_headline */}
      {article.ai_headline && article.ai_headline !== article.title && (
        <p className="text-xs text-gray-400">
          Original title: {article.title}
        </p>
      )}
    </div>
  );
}
