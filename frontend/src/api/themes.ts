import { api } from "./client";

export async function getAllThemes() {
  const response = await api.get("/api/themes/");
  return response.data;
}

export async function getMyThemes() {
  const response = await api.get("/api/themes/my");
  return response.data;
}

export async function subscribeToTheme(themeId: string) {
  return api.post(`/api/themes/${themeId}/subscribe`);
}

export async function unsubscribeFromTheme(themeId: string) {
  return api.delete(`/api/themes/${themeId}/subscribe`);
}