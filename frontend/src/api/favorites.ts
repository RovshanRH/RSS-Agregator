
import { api } from "./client";

export interface Favorite {
  article_id: string;
  added_at: string;
  title: string;
  link: string;
  summary: string | null;
  published_at: string;
  feed_title: string | null;
  feed_id?: string | null;
}

// Получить список избранного
export async function getFavorites(
  page: number = 1,
  size: number = 100
): Promise<Favorite[]> {
  const response = await api.get<Favorite[]>(
    "/api/favorites/",
    {
      params: { page, size }
    }
  );

  return response.data;
}

// Добавить статью в избранное
export async function addToFavorites(
  articleId: string
) {
  return api.post(`/api/favorites/${articleId}`);
}

// Удалить статью из избранного
export async function removeFromFavorites(
  articleId: string
) {
  return api.delete(`/api/favorites/${articleId}`);
}
