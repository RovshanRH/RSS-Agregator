export interface EventTheme {
  id: string;
  name: string;
}

export interface EventListItem {
  id: string;
  title: string;
  summary: string | null;
  occurred_at: string | null;
  created_at: string;
  article_count: number;
  sources: string[];
  themes: EventTheme[];
}

export interface EventsResponse {
  data: EventListItem[];
  page: number;
  limit: number;
  total: number;
}

export interface EventArticle {
  id: string;
  title: string;
  link: string;
  summary: string | null;
  published_at: string;

  source: {
    id: string;
    title: string;
    source_type: string;
  } | null;

  themes: EventTheme[];

  match_score: number | null;
  match_method: string | null;
}

export interface EventDetails {
  id: string;
  title: string;
  summary: string | null;
  occurred_at: string | null;
  created_at: string;
  updated_at: string;
  themes: EventTheme[];
  article_count: number;
  articles: EventArticle[];
}

export interface GetEventsParams {
  page?: number;
  limit?: number;
  q?: string;
  theme_id?: string;
}