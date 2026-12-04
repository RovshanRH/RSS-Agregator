
import { api } from "./client";

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface UserRegister {
  email: string;
  password: string;
}


export async function register(data: UserRegister) {
  const response = await api.post(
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
        "Content-Type": "application/x-www-form-urlencoded"
      }
    }
  );

  sessionStorage.setItem(
    "access_token",
    response.data.access_token
  );

  sessionStorage.setItem(
    "refresh_token",
    response.data.refresh_token
  );

  return response.data;
}


export async function logout() {
  const refreshToken = sessionStorage.getItem("refresh_token");

  try {
    if (refreshToken) {
      await api.post("/api/users/logout", {
        refresh_token: refreshToken
      });
    }
  } finally {
    sessionStorage.removeItem("access_token");
    sessionStorage.removeItem("refresh_token");
  }
}
