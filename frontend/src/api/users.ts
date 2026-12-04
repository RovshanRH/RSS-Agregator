import { api } from "./client";
import type { UserProfile } from "../types/user";

// Получить профиль текущего пользователя
export async function getMyProfile(): Promise<UserProfile> {
  const response = await api.get<UserProfile>("/api/users/me");

  return response.data;
}