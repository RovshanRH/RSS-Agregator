export type UserRole = "user" | "admin";

export interface User {
  id: string;
  name: string | null;
  email: string;
  role: UserRole;
  createdAt: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface RegisterData {
  email: string;
  password: string;
  name?: string;
}

export interface RegisterResponse {
  message: string;
  user_id: string;
}
