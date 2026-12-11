import { api } from "./client";
import type { Theme } from "../types/themes";

export interface ThemesPage {
  data: Theme[];
  page: number;
  limit: number;
  total: number;
}

export interface ThemeCreate {
  name: string;
}

export async function getAllThemes(): Promise<Theme[]> {
  const response = await api.get<Theme[]>("/api/themes", {
    params: { page: 1, limit: 100 },
  });
  return response.data;
}

export async function getMyThemes(
  page = 1,
  limit = 100,
): Promise<ThemesPage> {
  const response = await api.get<ThemesPage>("/api/users/me/themes", {
    params: { page, limit },
  });
  return response.data;
}

export async function subscribeToTheme(themeId: string): Promise<void> {
  await api.post("/api/users/me/themes", { theme_id: themeId });
}

export async function unsubscribeFromTheme(themeId: string): Promise<void> {
  await api.delete(`/api/users/me/themes/${themeId}`);
}

// Создание темы разрешено backend только администратору.
export async function createTheme(data: ThemeCreate): Promise<Theme> {
  const response = await api.post<Theme>("/api/themes", data);
  return response.data;
}
