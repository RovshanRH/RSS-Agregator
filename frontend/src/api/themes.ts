
import { api } from "./client";

import type { Theme } from "../types/themes";

export interface ThemeCreate {
  name: string;
  keywords: string[];
}

// Получить все доступные темы
export async function getAllThemes(): Promise<Theme[]> {
  const response = await api.get<Theme[]>(
    "/api/themes/"
  );

  return response.data;
}

// Получить темы, на которые подписан пользователь
export async function getMyThemes(): Promise<Theme[]> {
  const response = await api.get<Theme[]>(
    "/api/themes/my"
  );

  return response.data;
}

// Подписаться на тему
export async function subscribeToTheme(
  themeId: string
): Promise<void> {
  await api.post(
    `/api/themes/${themeId}/subscribe`
  );
}

// Отписаться от темы
export async function unsubscribeFromTheme(
  themeId: string
): Promise<void> {
  await api.delete(
    `/api/themes/${themeId}/subscribe`
  );
}

export async function createTheme(
  data: ThemeCreate
): Promise<Theme> {
  const response = await api.post<Theme>(
    "/api/themes/",
    data
  );

  return response.data;
}
