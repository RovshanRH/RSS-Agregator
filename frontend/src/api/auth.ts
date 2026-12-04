
import { api, clearTokens, saveTokens } from "./client";

import type {
  User,
  TokenResponse,
  RegisterData,
  RegisterResponse
} from "../types/auth";

export async function register(
  data: RegisterData
): Promise<RegisterResponse> {
  const response = await api.post<RegisterResponse>(
    "/api/users/register",
    data
  );

  return response.data;
}

export async function login(
  email: string,
  password: string
): Promise<TokenResponse> {
  const body = new URLSearchParams();

  body.append("username", email);
  body.append("password", password);

  const response = await api.post<TokenResponse>(
    "/api/users/login",
    body,
    {
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
      },
    }
  );

  saveTokens(response.data);

  return response.data;
}

export async function getMe(): Promise<User> {
  const response = await api.get<User>(
    "/api/users/me"
  );

  return response.data;
}

export async function logoutRequest(
  refreshToken: string
): Promise<void> {
  await api.post(
    "/api/users/logout",
    {
      refresh_token: refreshToken,
    }
  );
}


export function logoutLocal() {
  clearTokens();
}
