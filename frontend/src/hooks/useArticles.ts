"use client";

import useSWR from "swr";
import { getArticles } from "@/lib/api";
import type { ArticleFilters, ArticlesResponse } from "@/lib/types";

function buildKey(filters: ArticleFilters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value === undefined || value === null || value === "") continue;
    if (value === false) continue;
    if (key === "score_min" && value === 0) continue;
    params.set(key, String(value));
  }
  return `/api/articles?${params.toString()}`;
}

export function useArticles(filters: ArticleFilters = {}) {
  const key = buildKey(filters);
  const { data, error, isLoading, mutate } = useSWR<ArticlesResponse>(
    key,
    () => getArticles(filters),
    { revalidateOnFocus: false }
  );

  return {
    articles: data?.articles ?? [],
    total: data?.total ?? 0,
    page: data?.page ?? 1,
    pages: data?.pages ?? 1,
    isLoading,
    error,
    mutate,
  };
}
