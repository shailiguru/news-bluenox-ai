"use client";

import { TIER_OPTIONS, IMPACT_OPTIONS, SORT_OPTIONS } from "@/lib/constants";
import type { ArticleFilters } from "@/lib/types";

interface Props {
  filters: ArticleFilters;
  onChange: (filters: ArticleFilters) => void;
}

export default function FilterBar({ filters, onChange }: Props) {
  const update = (patch: Partial<ArticleFilters>) => {
    onChange({ ...filters, ...patch, page: 1 });
  };

  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4">
      <div className="flex flex-wrap gap-3 items-center">
        <input
          type="text"
          placeholder="Search articles..."
          value={filters.search || ""}
          onChange={(e) => update({ search: e.target.value })}
          className="flex-1 min-w-[200px] px-3 py-1.5 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
        />

        <select
          value={filters.tier ?? ""}
          onChange={(e) => {
            const v = e.target.value;
            update({ tier: v ? Number(v) : undefined });
          }}
          className="px-3 py-1.5 text-sm border border-gray-300 rounded-md bg-white"
        >
          {TIER_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>

        <select
          value={filters.impact || ""}
          onChange={(e) => update({ impact: e.target.value || undefined })}
          className="px-3 py-1.5 text-sm border border-gray-300 rounded-md bg-white"
        >
          {IMPACT_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>

        <select
          value={filters.sort_by || "score"}
          onChange={(e) => update({ sort_by: e.target.value })}
          className="px-3 py-1.5 text-sm border border-gray-300 rounded-md bg-white"
        >
          {SORT_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              Sort: {opt.label}
            </option>
          ))}
        </select>

        <label className="flex items-center gap-1.5 text-sm text-gray-600 cursor-pointer">
          <input
            type="checkbox"
            checked={filters.summarized_only || false}
            onChange={(e) => update({ summarized_only: e.target.checked || undefined })}
            className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
          />
          Summarized only
        </label>

        <div className="flex items-center gap-2">
          <label className="text-xs text-gray-500">Min score:</label>
          <input
            type="range"
            min={0}
            max={100}
            step={5}
            value={filters.score_min ?? 0}
            onChange={(e) => update({ score_min: Number(e.target.value) })}
            className="w-24"
          />
          <span className="text-xs text-gray-600 w-8">
            {filters.score_min ?? 0}
          </span>
        </div>
      </div>
    </div>
  );
}
