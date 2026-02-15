import type {
  Article,
  ArticleFilters,
  ArticlesResponse,
  BreakingResponse,
  CategoriesResponse,
  ScoringStats,
  ScoringWeights,
  ScrapeStatus,
  SettingsResponse,
} from "./types";

const BASE = "/api";

async function fetchJSON<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  });
  if (!res.ok) {
    throw new Error(`API error: ${res.status} ${res.statusText}`);
  }
  return res.json();
}

/** Build URLSearchParams, skipping empty/default values */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function buildParams(filters: Record<string, any>): URLSearchParams {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    // Skip undefined, null, empty strings
    if (value === undefined || value === null || value === "") continue;
    // Skip false booleans (only send when true)
    if (value === false) continue;
    // Skip score_min=0 (default, means no filter)
    if (key === "score_min" && value === 0) continue;
    params.set(key, String(value));
  }
  return params;
}

// ── Articles ───────────────────────────────────────────────

export async function getArticles(
  filters: ArticleFilters = {}
): Promise<ArticlesResponse> {
  const params = buildParams(filters);
  return fetchJSON(`${BASE}/articles?${params}`);
}

export async function getArticle(id: number): Promise<Article> {
  return fetchJSON(`${BASE}/articles/${id}`);
}

export async function getBreakingNews(): Promise<BreakingResponse> {
  return fetchJSON(`${BASE}/articles/breaking`);
}

export async function getCategories(): Promise<CategoriesResponse> {
  return fetchJSON(`${BASE}/articles/categories`);
}

export async function generateLinkedIn(
  id: number
): Promise<{
  status?: string;
  format?: string;
  content?: string;
  draft_id?: number;
  error?: string;
}> {
  return fetchJSON(`${BASE}/articles/${id}/generate-linkedin`, { method: "POST" });
}

export async function generateNewsletter(
  id: number
): Promise<{
  status?: string;
  format?: string;
  content?: string;
  draft_id?: number;
  error?: string;
}> {
  return fetchJSON(`${BASE}/articles/${id}/generate-newsletter`, { method: "POST" });
}

export async function summarizeArticle(
  id: number
): Promise<{
  status: string;
  article_id: number;
  headline?: string;
  summary?: string;
  impact_level?: string;
  error?: string;
}> {
  return fetchJSON(`${BASE}/articles/${id}/summarize`, { method: "POST" });
}

// ── Scraping ───────────────────────────────────────────────

export async function triggerScrape(): Promise<{
  status: string;
  task_id: string;
}> {
  return fetchJSON(`${BASE}/scrape`, { method: "POST" });
}

export async function getScrapeStatus(
  taskId: string
): Promise<ScrapeStatus> {
  return fetchJSON(`${BASE}/scrape/status/${taskId}`);
}

export async function getScrapeHistory(): Promise<{
  runs: Array<Record<string, unknown>>;
}> {
  return fetchJSON(`${BASE}/scrape/history`);
}

// ── Scoring ────────────────────────────────────────────────

export async function scoreUnscored(): Promise<{
  status: string;
  scored: number;
}> {
  return fetchJSON(`${BASE}/scoring/score-unscored`, { method: "POST" });
}

export async function recalculateScores(): Promise<{
  status: string;
  recalculated: number;
}> {
  return fetchJSON(`${BASE}/scoring/recalculate`, { method: "POST" });
}

export async function getScoringWeights(): Promise<{
  weights: ScoringWeights;
}> {
  return fetchJSON(`${BASE}/scoring/weights`);
}

export async function getScoringStats(): Promise<ScoringStats> {
  return fetchJSON(`${BASE}/scoring/stats`);
}

export async function getArticleScores(
  id: number
): Promise<Record<string, unknown>> {
  return fetchJSON(`${BASE}/scoring/article/${id}`);
}

// ── Settings ───────────────────────────────────────────────

export async function getSettings(): Promise<SettingsResponse> {
  return fetchJSON(`${BASE}/settings`);
}

export async function updateSettings(
  settings: Record<string, string>
): Promise<void> {
  await fetchJSON(`${BASE}/settings`, {
    method: "PUT",
    body: JSON.stringify({ settings }),
  });
}
