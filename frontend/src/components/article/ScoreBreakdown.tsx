"use client";

import type { ScoreBreakdown as ScoreBreakdownType } from "@/lib/types";
import { SCORE_DIMENSIONS } from "@/lib/constants";

interface Props {
  breakdown: ScoreBreakdownType;
  totalScore: number;
}

function barColor(score: number): string {
  if (score >= 70) return "bg-green-500";
  if (score >= 40) return "bg-yellow-500";
  return "bg-red-400";
}

export default function ScoreBreakdown({ breakdown, totalScore }: Props) {
  return (
    <div className="bg-white rounded-lg border border-gray-200 p-5">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-gray-900">
          Relevance Score Breakdown
        </h3>
        <span className="text-lg font-bold text-gray-900">
          {Math.round(totalScore)}/100
        </span>
      </div>

      <div className="space-y-3">
        {SCORE_DIMENSIONS.map((dim) => {
          const value =
            breakdown[dim.key as keyof ScoreBreakdownType] ?? 0;
          return (
            <div key={dim.key}>
              <div className="flex items-center justify-between text-xs mb-1">
                <span className="text-gray-600">
                  {dim.label}{" "}
                  <span className="text-gray-400">({dim.weight})</span>
                </span>
                <span className="font-medium text-gray-700">
                  {Math.round(value)}
                </span>
              </div>
              <div className="w-full bg-gray-100 rounded-full h-2">
                <div
                  className={`h-2 rounded-full transition-all ${barColor(value)}`}
                  style={{ width: `${Math.min(value, 100)}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
