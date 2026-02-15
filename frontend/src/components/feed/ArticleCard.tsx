"use client";

import { useState } from "react";
import Link from "next/link";
import type { Article } from "@/lib/types";
import { summarizeArticle, generateLinkedIn, generateNewsletter } from "@/lib/api";
import {
  scoreBadgeColor,
  impactBadgeColor,
  tierBadge,
  formatDate,
  truncate,
} from "@/lib/utils";
import ContentDraft from "./ContentDraft";

interface Props {
  article: Article;
  onSummarized?: () => void;
}

type DraftType = "linkedin" | "newsletter";

interface DraftState {
  content: string;
  format: DraftType;
}

export default function ArticleCard({ article, onSummarized }: Props) {
  const [summarizing, setSummarizing] = useState(false);
  const [generating, setGenerating] = useState<DraftType | null>(null);
  const [draft, setDraft] = useState<DraftState | null>(null);
  const [error, setError] = useState<string | null>(null);

  const headline = article.ai_headline || article.title;
  const score = article.relevance_score;
  const badge = scoreBadgeColor(score);
  const impact = impactBadgeColor(article.impact_level);
  const tier = tierBadge(article.source_tier);
  const hasSummary = !!article.summary;

  const handleSummarize = async () => {
    setSummarizing(true);
    setError(null);
    try {
      const result = await summarizeArticle(article.id);
      if (result.error) {
        setError(result.error);
      } else {
        onSummarized?.();
      }
    } catch (e) {
      setError(`Failed: ${e}`);
    } finally {
      setSummarizing(false);
    }
  };

  const handleGenerate = async (type: DraftType) => {
    setGenerating(type);
    setError(null);
    setDraft(null);
    try {
      const result =
        type === "linkedin"
          ? await generateLinkedIn(article.id)
          : await generateNewsletter(article.id);

      if (result.error) {
        setError(result.error);
      } else if (result.content) {
        setDraft({ content: result.content, format: type });
      }
    } catch (e) {
      setError(`Failed: ${e}`);
    } finally {
      setGenerating(null);
    }
  };

  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4 hover:shadow-md transition-shadow">
      {/* Breaking badge */}
      {article.is_breaking && (
        <div className="mb-2">
          <span className="inline-block px-2 py-0.5 text-xs font-bold bg-red-100 text-red-700 rounded-full ring-1 ring-red-300 animate-pulse">
            BREAKING
          </span>
        </div>
      )}

      <div className="flex items-start justify-between gap-3">
        {/* Content */}
        <div className="flex-1 min-w-0">
          <Link
            href={`/article/${article.id}`}
            className="text-sm font-semibold text-gray-900 hover:text-blue-600 line-clamp-2"
          >
            {headline}
          </Link>

          <div className="flex items-center gap-2 mt-1.5 flex-wrap">
            <span className={`inline-block px-1.5 py-0.5 text-[10px] font-bold rounded ${tier.className}`}>
              {tier.label}
            </span>
            <span className="text-xs text-gray-500">
              {article.source_name || "Unknown"}
            </span>
            {article.impact_level && (
              <span className={`inline-block px-2 py-0.5 text-[10px] font-medium rounded-full ${impact}`}>
                {article.impact_level}
              </span>
            )}
            <span className="text-xs text-gray-400">
              {formatDate(article.published_at || article.scraped_at)}
            </span>
          </div>

          {/* Summary preview */}
          {article.summary && (
            <p className="text-xs text-gray-600 mt-2 line-clamp-2">
              {truncate(article.summary, 180)}
            </p>
          )}

          {/* Topics */}
          {article.topics && article.topics.length > 0 && (
            <div className="flex gap-1.5 mt-2 flex-wrap">
              {article.topics.slice(0, 3).map((topic) => (
                <span
                  key={topic}
                  className="inline-block px-2 py-0.5 text-[10px] bg-gray-100 text-gray-600 rounded-full"
                >
                  {topic}
                </span>
              ))}
            </div>
          )}
        </div>

        {/* Score badge */}
        <div className="flex flex-col items-end gap-2 flex-shrink-0">
          <span
            className={`inline-block px-3 py-1.5 text-sm font-bold rounded-full ${badge}`}
          >
            {score !== null ? Math.round(score) : "--"}
          </span>
        </div>
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between mt-3 pt-3 border-t border-gray-100">
        <div className="flex items-center gap-3 flex-1 min-w-0">
          {article.ai_key_takeaway && (
            <p className="text-[11px] text-gray-500 italic flex-1 mr-3 line-clamp-1">
              {article.ai_key_takeaway}
            </p>
          )}
        </div>

        <div className="flex items-center gap-2 flex-shrink-0">
          {/* Summarize button — only for unsummarized articles */}
          {!hasSummary && (
            <button
              onClick={handleSummarize}
              disabled={summarizing}
              className={`px-3 py-1 text-xs font-medium rounded-md transition-colors ${
                summarizing
                  ? "bg-purple-100 text-purple-400 cursor-wait"
                  : "bg-purple-50 text-purple-700 hover:bg-purple-100 border border-purple-200"
              }`}
            >
              {summarizing ? (
                <span className="flex items-center gap-1.5">
                  <span className="inline-block w-3 h-3 border-2 border-purple-400 border-t-transparent rounded-full animate-spin" />
                  Summarizing…
                </span>
              ) : (
                "✨ Summarize"
              )}
            </button>
          )}

          {/* LinkedIn + Newsletter buttons — only for summarized articles */}
          {hasSummary && (
            <>
              <button
                onClick={() => handleGenerate("linkedin")}
                disabled={generating !== null}
                className={`px-3 py-1 text-xs font-medium rounded-md transition-colors ${
                  generating === "linkedin"
                    ? "bg-blue-100 text-blue-400 cursor-wait"
                    : "bg-blue-50 text-blue-700 hover:bg-blue-100 border border-blue-200"
                }`}
              >
                {generating === "linkedin" ? (
                  <span className="flex items-center gap-1.5">
                    <span className="inline-block w-3 h-3 border-2 border-blue-400 border-t-transparent rounded-full animate-spin" />
                    Generating…
                  </span>
                ) : (
                  "📝 LinkedIn"
                )}
              </button>

              <button
                onClick={() => handleGenerate("newsletter")}
                disabled={generating !== null}
                className={`px-3 py-1 text-xs font-medium rounded-md transition-colors ${
                  generating === "newsletter"
                    ? "bg-green-100 text-green-400 cursor-wait"
                    : "bg-green-50 text-green-700 hover:bg-green-100 border border-green-200"
                }`}
              >
                {generating === "newsletter" ? (
                  <span className="flex items-center gap-1.5">
                    <span className="inline-block w-3 h-3 border-2 border-green-400 border-t-transparent rounded-full animate-spin" />
                    Generating…
                  </span>
                ) : (
                  "📰 Newsletter"
                )}
              </button>
            </>
          )}

          <a
            href={article.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs font-medium text-blue-600 hover:text-blue-800"
            onClick={(e) => e.stopPropagation()}
          >
            Read source →
          </a>
        </div>
      </div>

      {/* Generated content draft */}
      {draft && (
        <ContentDraft
          content={draft.content}
          format={draft.format}
          onClose={() => setDraft(null)}
        />
      )}

      {/* Error message */}
      {error && (
        <p className="text-xs text-red-500 mt-2">{error}</p>
      )}
    </div>
  );
}
