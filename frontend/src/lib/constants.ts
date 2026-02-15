export const TIER_OPTIONS = [
  { value: "", label: "All Tiers" },
  { value: "1", label: "Tier 1 (Primary)" },
  { value: "2", label: "Tier 2 (Secondary)" },
  { value: "3", label: "Tier 3 (Niche)" },
];

export const IMPACT_OPTIONS = [
  { value: "", label: "All Impact" },
  { value: "Breaking", label: "Breaking" },
  { value: "High", label: "High" },
  { value: "Medium", label: "Medium" },
  { value: "Low", label: "Low" },
];

export const SORT_OPTIONS = [
  { value: "score", label: "Relevance Score" },
  { value: "date", label: "Date" },
  { value: "source", label: "Source" },
];

export const SCORE_DIMENSIONS = [
  { key: "ai_pm_relevance", label: "AI PM Relevance", weight: "25%" },
  { key: "recency", label: "Recency", weight: "20%" },
  { key: "source_authority", label: "Source Authority", weight: "15%" },
  { key: "cross_source_coverage", label: "Cross-Source", weight: "15%" },
  { key: "domain_relevance", label: "Domain Relevance", weight: "15%" },
  { key: "novelty", label: "Novelty", weight: "10%" },
];
