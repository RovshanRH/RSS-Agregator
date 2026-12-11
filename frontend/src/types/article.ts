export interface ArticleFeed {
  id: string;
  title: string;
}

export interface ArticleTheme {
  id: string;
  name: string;
}

export interface Article {
  id: string;
  feed_id: string;
  title: string;
  link: string;
  summary: string | null;
  published_at: string;
  feed?: ArticleFeed | null;
  themes?: ArticleTheme[];
  is_favorite?: boolean;
}

export interface FeedResponse {
  data: Article[];
  page: number;
  limit: number;
  total: number;
}
