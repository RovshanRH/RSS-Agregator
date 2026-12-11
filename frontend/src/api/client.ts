import axios, { type InternalAxiosRequestConfig } from "axios";
import type { TokenResponse } from "../types/auth";

// Пустой VITE_API_URL означает запросы на тот же домен.
// Локально Vite и в production Nginx проксируют /api на FastAPI.
const BASE_URL = (import.meta.env.VITE_API_URL ?? "")
  .trim()
  .replace(/\/+$/, "");

export const api = axios.create({ baseURL: BASE_URL });

function clearTokens() {
  sessionStorage.removeItem("access_token");
  sessionStorage.removeItem("refresh_token");
}

function saveTokens(tokens: TokenResponse) {
  sessionStorage.setItem("access_token", tokens.access_token);
  sessionStorage.setItem("refresh_token", tokens.refresh_token);
}

let refreshPromise: Promise<string> | null = null;

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem("access_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

type RetryConfig = InternalAxiosRequestConfig & { _retry?: boolean };

api.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    if (!axios.isAxiosError(error)) return Promise.reject(error);

    const originalRequest = error.config as RetryConfig | undefined;
    if (
      error.response?.status !== 401 ||
      !originalRequest ||
      originalRequest._retry
    ) {
      return Promise.reject(error);
    }

    const url = originalRequest.url ?? "";
    const authEndpoints = [
      "/api/auth/login",
      "/api/auth/register",
      "/api/auth/refresh",
    ];
    if (authEndpoints.some((path) => url.includes(path))) {
      return Promise.reject(error);
    }

    const refreshToken = sessionStorage.getItem("refresh_token");
    if (!refreshToken) {
      clearTokens();
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      if (!refreshPromise) {
        refreshPromise = axios
          .post<TokenResponse>(`${BASE_URL}/api/auth/refresh`, {
            refresh_token: refreshToken,
          })
          .then((response) => {
            saveTokens(response.data);
            return response.data.access_token;
          })
          .catch((refreshError: unknown) => {
            clearTokens();
            throw refreshError;
          })
          .finally(() => {
            refreshPromise = null;
          });
      }

      const accessToken = await refreshPromise;
      originalRequest.headers.Authorization = `Bearer ${accessToken}`;
      return api(originalRequest);
    } catch (refreshError) {
      clearTokens();
      return Promise.reject(refreshError);
    }
  },
);

export { clearTokens, saveTokens };
