import { api } from "./client";

export interface Feed {
  id: string;
  url: string;
  title: string;
  description?: string | null;
  last_fetched_at?: string | null;
}

export async function getMyFeeds(): Promise<Feed[]> {
  const response = await api.get<Feed[]>("/api/feeds/");
  return response.data;
}

export async function addFeed(url: string) {
  const response = await api.post("/api/feeds/", { url });
  return response.data;
}

export const unsubscribeFromFeed = async (feedId: string) => {
  const response = await api.delete(
    `/api/feeds/${feedId}/subscribe`
  );

  return response.data;
};