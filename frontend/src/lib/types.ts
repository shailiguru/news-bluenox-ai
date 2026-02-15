export interface ScoreBreakdown {
  ai_pm_relevance: number | null;
  recency: number | null;
  source_authority: number | null;
  cross_source_coverage: number | null;
  domain_relevance: number | null;
  novelty: number | null;
}

export interface Article {
  id: number;
  external_id: string | null;
  source_id: number | null;
  source_name: string | null;
  source_tier: number | null;
  title: string;
  url: string;
  author: string | null;
  published_at: string | null;
  scraped_at: string | null;
  ai_headline: string | null;
  summary: string | null;
  ai_key_takeaway: string | null;
  impact_level: string | null;
  topics: string[] | null;
  is_breaking: boolean;
  relevance_score: number | null;
  score_breakdown: ScoreBreakdown | null;
}

export interface ArticlesResponse {
  articles: Article[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
}

export interface ArticleFilters {
  source?: string;
  topic?: string;
  tier?: number;
  impact?: string;
  is_breaking?: boolean;
  summarized_only?: boolean;
  score_min?: number;
  search?: string;
  sort_by?: string;
  sort_order?: string;
  page?: number;
  per_page?: number;
}

export interface BreakingResponse {
  breaking: Article[];
  count: number;
}

export interface Category {
  name: string;
  count: number;
}

export interface CategoriesResponse {
  categories: Category[];
}

export interface ScrapeResult {
  status: string;
  new_articles: number;
  summarized: number;
  errors: string[];
  duration_seconds: number;
}

export interface ScrapeStatus {
  status: string;
  result?: ScrapeResult;
}

export interface ScrapeRun {
  id: number;
  run_type: string;
  started_at: string;
  completed_at: string | null;
  articles_found: number;
  articles_new: number;
  articles_summarized: number;
  errors: string | null;
  duration_seconds: number | null;
}

export interface ScoringStats {
  total_articles: number;
  scored_articles: number;
  unscored_articles: number;
  breaking_articles: number;
  average_score: number;
  distribution: {
    high_70_plus: number;
    medium_40_to_70: number;
    low_under_40: number;
  };
}

export interface ScoringWeights {
  ai_pm_relevance: number;
  recency: number;
  source_authority: number;
  cross_source_coverage: number;
  domain_relevance: number;
  novelty: number;
}

export interface SettingsResponse {
  settings: Record<string, string>;
}
