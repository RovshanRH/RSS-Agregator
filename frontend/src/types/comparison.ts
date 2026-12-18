/**
 * Статусы проверки кандидата.
 */
export type MatchReviewStatus =
  | "pending"
  | "accepted"
  | "related"
  | "rejected";

/**
 * Тема статьи.
 */
export interface CandidateTheme {
  id: string;
  name: string;
}

/**
 * Источник публикации.
 */
export interface CandidateFeed {
  id: string;
  title: string | null;
  url: string;
}

/**
 * Статья внутри кандидата на совпадение.
 */
export interface CandidateArticle {
  id: string;
  feed_id: string;
  title: string;
  link: string;
  summary: string | null;
  published_at: string | null;
  feed: CandidateFeed | null;
  themes: CandidateTheme[];
}

/**
 * Новостное событие, если кандидат уже принят.
 */
export interface CandidateEvent {
  id: string;
  title: string;
}

/**
 * Кандидат на объединение двух публикаций.
 */
export interface MatchCandidate {
  id: string;

  article_a_id: string;
  article_b_id: string;

  article_a: CandidateArticle;
  article_b: CandidateArticle;

  score: number;
  text_score: number | null;
  title_score: number | null;
  summary_score: number | null;
  theme_score: number | null;
  time_score: number | null;

  hours_difference: number | null;
  shared_themes: string[];
  match_method: string | null;

  review_status: MatchReviewStatus;
  event_id: string | null;
  event: CandidateEvent | null;

  created_at: string;
  updated_at: string;
  reviewed_at: string | null;
}

/**
 * Ответ API со списком кандидатов.
 */
export interface MatchCandidatesResponse {
  data: MatchCandidate[];
  page: number;
  limit: number;
  total: number;
}

/**
 * Параметры запроса кандидатов.
 */
export interface GetMatchCandidatesParams {
  page?: number;
  limit?: number;
  review_status?: MatchReviewStatus;
}