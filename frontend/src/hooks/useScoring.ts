"use client";

import useSWR from "swr";
import { getScoringStats, getScoringWeights } from "@/lib/api";
import type { ScoringStats, ScoringWeights } from "@/lib/types";

export function useScoringStats() {
  const { data, error, isLoading, mutate } = useSWR<ScoringStats>(
    "/api/scoring/stats",
    getScoringStats,
    { revalidateOnFocus: false }
  );

  return {
    stats: data,
    isLoading,
    error,
    mutate,
  };
}

export function useScoringWeights() {
  const { data, error, isLoading, mutate } = useSWR<{ weights: ScoringWeights }>(
    "/api/scoring/weights",
    getScoringWeights,
    { revalidateOnFocus: false }
  );

  return {
    weights: data?.weights,
    isLoading,
    error,
    mutate,
  };
}
