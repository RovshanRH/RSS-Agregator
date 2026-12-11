import { api } from "./client";

export interface Feed {
  id: string;
  url: string;
  title: string;
  description?: string | null;
  last_fetched_at?: string | null;
  createdAt?: string;
}

export interface FeedPage {
  data: Feed[];
  page: number;
  limit: number;
  total: number;
}

export async function getAvailableSources(
  page = 1,
  limit = 100,
  q = "",
): Promise<FeedPage> {
  const response = await api.get<FeedPage>("/api/sources", {
    params: { page, limit, ...(q.trim() ? { q: q.trim() } : {}) },
  });
  return response.data;
}

export async function getMySources(
  page = 1,
  limit = 100,
): Promise<FeedPage> {
  const response = await api.get<FeedPage>("/api/users/me/sources", {
    params: { page, limit },
  });
  return response.data;
}

export async function subscribeToSource(sourceId: string): Promise<void> {
  await api.post("/api/users/me/sources", { source_id: sourceId });
}

export async function unsubscribeFromFeed(sourceId: string): Promise<void> {
  await api.delete(`/api/users/me/sources/${sourceId}`);
}

export interface AddSourceResponse {
  source: Feed;
  new_articles: number;
}

// Создание новой RSS-ленты разрешено backend только пользователю с ролью admin.
export async function addFeed(url: string): Promise<AddSourceResponse> {
  const response = await api.post<AddSourceResponse>("/api/sources", { url });
  return response.data;
}
