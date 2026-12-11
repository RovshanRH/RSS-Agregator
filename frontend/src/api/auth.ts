import { api, clearTokens, saveTokens } from "./client";
import type {
  User,
  TokenResponse,
  RegisterData,
  RegisterResponse,
} from "../types/auth";

export async function register(data: RegisterData): Promise<RegisterResponse> {
  const response = await api.post<RegisterResponse>("/api/auth/register", data);
  return response.data;
}

export async function login(
  email: string,
  password: string,
): Promise<TokenResponse> {
  const response = await api.post<TokenResponse>("/api/auth/login", {
    email,
    password,
  });
  saveTokens(response.data);
  return response.data;
}

export async function getMe(): Promise<User> {
  const response = await api.get<User>("/api/users/me");
  return response.data;
}

export async function logoutRequest(): Promise<void> {
  await api.delete("/api/auth/logout");
}

export function logoutLocal() {
  clearTokens();
}
