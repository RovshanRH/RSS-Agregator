import { api } from "./client";

export interface Article {
  id: string;
  feed_id: string;
  title: string;
  link: string;
  summary?: string | null;
  published_at: string;
  feed?: {
    id: string;
    title: string;
  };
  themes?: {
    id: string;
    name: string;
  }[];
}

export interface FeedResponse {
  data: Article[];
  page: number;
  size: number;
  total: number;
}

export async function getMyFeed(
  page: number = 1,
  size: number = 10
) {
  const response = await api.get<FeedResponse>(
    "/api/articles/my-feed",
    {
      params: { page, size }
    }
  );

  return response.data;
}