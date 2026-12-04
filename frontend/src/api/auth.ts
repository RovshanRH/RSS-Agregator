import { api } from "./client";

export async function login(email: string, password: string) {
  const body = new URLSearchParams();

  body.append("username", email);
  body.append("password", password);

  const response = await api.post(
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

export function logout() {
  sessionStorage.removeItem("access_token");
  sessionStorage.removeItem("refresh_token");
}