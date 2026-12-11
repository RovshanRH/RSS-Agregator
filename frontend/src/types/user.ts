import type { UserRole } from "./auth";

export interface UserProfile {
  id: string;
  name: string | null;
  email: string;
  role: UserRole;
  createdAt: string;
}
