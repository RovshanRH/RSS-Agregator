import { api } from "./client";

export interface Theme {
  id: string;
  name: string;
}

export async function getAllThemes(): Promise<Theme[]> {
  const response = await api.get<Theme[]>("/api/themes/");
  return response.data;
}

export async function getMyThemes(): Promise<Theme[]> {
  const response = await api.get<Theme[]>("/api/themes/my");
  return response.data;
}

export async function subscribeToTheme(themeId: string) {
  return api.post(`/api/themes/${themeId}/subscribe`);
}

export async function unsubscribeFromTheme(themeId: string) {
  return api.delete(`/api/themes/${themeId}/subscribe`);
}