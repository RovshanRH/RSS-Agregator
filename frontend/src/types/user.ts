export interface UserProfile {
  id: string;
  email: string;
  createdAt: string;

  subscriptions_count: number;
  themes_count: number;
  favorites_count: number;
}