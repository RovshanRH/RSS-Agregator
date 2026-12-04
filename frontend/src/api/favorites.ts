import { api } from "./client";

export async function getFavorites() {
  const response = await api.get("/api/favorites/");
  return response.data;
}

export async function addToFavorites(articleId: string) {
  return api.post(`/api/favorites/${articleId}`);
}

export async function removeFromFavorites(articleId: string) {
  return api.delete(`/api/favorites/${articleId}`);
}