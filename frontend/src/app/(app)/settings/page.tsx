"use client";

import { useState, useCallback } from "react";
import useSWR from "swr";
import {
  triggerScrape,
  getScrapeStatus,
  getScrapeHistory,
  scoreUnscored,
  recalculateScores,
} from "@/lib/api";
import { useScoringStats, useScoringWeights } from "@/hooks/useScoring";
import { SCORE_DIMENSIONS } from "@/lib/constants";
import { formatDate } from "@/lib/utils";

export default function SettingsPage() {
  const { stats, mutate: refreshStats } = useScoringStats();
  const { weights } = useScoringWeights();
  const { data: historyData, mutate: refreshHistory } = useSWR(
    "/api/scrape/history",
    getScrapeHistory,
    { revalidateOnFocus: false }
  );
  const runs = historyData?.runs ?? [];

  // Action states
  const [scrapeStatus, setScrapeStatus] = useState<string | null>(null);
  const [scoreMsg, setScoreMsg] = useState<string | null>(null);
  const [recalcMsg, setRecalcMsg] = useState<string | null>(null);

  const handleScrape = useCallback(async () => {
    setScrapeStatus("starting...");
    try {
      const { task_id } = await triggerScrape();
      setScrapeStatus("running...");

      // Poll for completion
      const poll = setInterval(async () => {
        try {
          const status = await getScrapeStatus(task_id);
          if (status.status === "completed") {
            clearInterval(poll);
            const r = status.result;
            setScrapeStatus(
              `Done: ${r?.new_articles ?? 0} new, ${r?.summarized ?? 0} summarized in ${r?.duration_seconds?.toFixed(1) ?? "?"}s`
            );
            refreshHistory();
            refreshStats();
          }
        } catch {
          clearInterval(poll);
          setScrapeStatus("Error checking status");
        }
      }, 3000);
    } catch (e) {
      setScrapeStatus(`Error: ${e}`);
    }
  }, [refreshHistory, refreshStats]);

  const handleScore = useCallback(async () => {
    setScoreMsg("scoring...");
    try {
      const result = await scoreUnscored();
      setScoreMsg(`Scored ${result.scored} articles`);
      refreshStats();
    } catch (e) {
      setScoreMsg(`Error: ${e}`);
    }
  }, [refreshStats]);

  const handleRecalc = useCallback(async () => {
    setRecalcMsg("recalculating...");
    try {
      const result = await recalculateScores();
      setRecalcMsg(`Recalculated ${result.recalculated} articles`);
      refreshStats();
    } catch (e) {
      setRecalcMsg(`Error: ${e}`);
    }
  }, [refreshStats]);

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
        <p className="text-sm text-gray-500 mt-0.5">
          Manage scraping, scoring, and alerts
        </p>
      </div>

      {/* Actions */}
      <div className="bg-white rounded-lg border border-gray-200 p-5">
        <h2 className="text-sm font-semibold text-gray-900 mb-4">Actions</h2>
        <div className="flex flex-wrap gap-3">
          <div className="space-y-1">
            <button
              onClick={handleScrape}
              className="px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 transition-colors"
            >
              Trigger Scrape
            </button>
            {scrapeStatus && (
              <p className="text-xs text-gray-500">{scrapeStatus}</p>
            )}
          </div>

          <div className="space-y-1">
            <button
              onClick={handleScore}
              className="px-4 py-2 bg-green-600 text-white text-sm font-medium rounded-lg hover:bg-green-700 transition-colors"
            >
              Score Unscored
            </button>
            {scoreMsg && (
              <p className="text-xs text-gray-500">{scoreMsg}</p>
            )}
          </div>

          <div className="space-y-1">
            <button
              onClick={handleRecalc}
              className="px-4 py-2 bg-orange-600 text-white text-sm font-medium rounded-lg hover:bg-orange-700 transition-colors"
            >
              Recalculate All
            </button>
            {recalcMsg && (
              <p className="text-xs text-gray-500">{recalcMsg}</p>
            )}
          </div>
        </div>
      </div>

      {/* Scoring Stats */}
      <div className="bg-white rounded-lg border border-gray-200 p-5">
        <h2 className="text-sm font-semibold text-gray-900 mb-4">
          Scoring Statistics
        </h2>
        {stats ? (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            <div>
              <p className="text-gray-500">Total</p>
              <p className="text-lg font-bold">{stats.total_articles}</p>
            </div>
            <div>
              <p className="text-gray-500">Scored</p>
              <p className="text-lg font-bold">{stats.scored_articles}</p>
            </div>
            <div>
              <p className="text-gray-500">Avg Score</p>
              <p className="text-lg font-bold">{stats.average_score.toFixed(1)}</p>
            </div>
            <div>
              <p className="text-gray-500">Breaking</p>
              <p className="text-lg font-bold text-red-600">
                {stats.breaking_articles}
              </p>
            </div>
            <div>
              <p className="text-gray-500">High (70+)</p>
              <p className="font-bold text-green-600">
                {stats.distribution.high_70_plus}
              </p>
            </div>
            <div>
              <p className="text-gray-500">Medium (40-70)</p>
              <p className="font-bold text-yellow-600">
                {stats.distribution.medium_40_to_70}
              </p>
            </div>
            <div>
              <p className="text-gray-500">Low (&lt;40)</p>
              <p className="font-bold text-red-500">
                {stats.distribution.low_under_40}
              </p>
            </div>
            <div>
              <p className="text-gray-500">Unscored</p>
              <p className="font-bold">{stats.unscored_articles}</p>
            </div>
          </div>
        ) : (
          <p className="text-gray-400 text-sm">Loading...</p>
        )}
      </div>

      {/* Scoring Weights */}
      <div className="bg-white rounded-lg border border-gray-200 p-5">
        <h2 className="text-sm font-semibold text-gray-900 mb-4">
          Scoring Weights
        </h2>
        {weights ? (
          <div className="space-y-2">
            {SCORE_DIMENSIONS.map((dim) => {
              const w =
                weights[dim.key as keyof typeof weights] ?? 0;
              return (
                <div
                  key={dim.key}
                  className="flex items-center justify-between text-sm"
                >
                  <span className="text-gray-600">{dim.label}</span>
                  <span className="font-medium text-gray-900">
                    {(w * 100).toFixed(0)}%
                  </span>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="text-gray-400 text-sm">Loading...</p>
        )}
      </div>

      {/* Scrape History */}
      <div className="bg-white rounded-lg border border-gray-200 p-5">
        <h2 className="text-sm font-semibold text-gray-900 mb-4">
          Scrape History
        </h2>
        {runs.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-200 text-left text-xs text-gray-500 uppercase">
                  <th className="pb-2 pr-4">Type</th>
                  <th className="pb-2 pr-4">Started</th>
                  <th className="pb-2 pr-4">New</th>
                  <th className="pb-2 pr-4">Summarized</th>
                  <th className="pb-2 pr-4">Duration</th>
                </tr>
              </thead>
              <tbody>
                {runs.slice(0, 10).map((run: Record<string, unknown>, i: number) => (
                  <tr key={i} className="border-b border-gray-100">
                    <td className="py-2 pr-4">
                      <span className="px-2 py-0.5 text-xs bg-gray-100 rounded">
                        {String(run.run_type || "")}
                      </span>
                    </td>
                    <td className="py-2 pr-4 text-gray-600">
                      {formatDate(String(run.started_at || ""))}
                    </td>
                    <td className="py-2 pr-4 font-medium">
                      {String(run.articles_new ?? 0)}
                    </td>
                    <td className="py-2 pr-4 font-medium">
                      {String(run.articles_summarized ?? 0)}
                    </td>
                    <td className="py-2 pr-4 text-gray-500">
                      {run.duration_seconds
                        ? `${Number(run.duration_seconds).toFixed(1)}s`
                        : "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-gray-400 text-sm">No scrape runs yet.</p>
        )}
      </div>
    </div>
  );
}
