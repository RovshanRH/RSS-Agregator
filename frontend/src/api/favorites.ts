import { api } from "./client";
import type { ArticleTheme } from "../types/article";

export interface Favorite {
  article_id: string;
  added_at: string;
  title: string;
  link: string;
  summary: string | null;
  published_at: string;
  source_id: string;
  source_title: string;
  themes: ArticleTheme[];
}

export interface FavoritesPage {
  data: Favorite[];
  page: number;
  limit: number;
  total: number;
}

export async function getFavorites(
  page = 1,
  limit = 100,
): Promise<FavoritesPage> {
  const response = await api.get<FavoritesPage>("/api/favorites/", {
    params: { page, limit },
  });
  return response.data;
}

export async function addToFavorites(articleId: string): Promise<void> {
  await api.post("/api/favorites", { article_id: articleId });
}

export async function removeFromFavorites(articleId: string): Promise<void> {
  await api.delete(`/api/favorites/${articleId}`);
}
