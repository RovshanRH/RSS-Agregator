import { api } from "./client";

export async function getMyFeeds() {
  const response = await api.get("/api/feeds/");
  return response.data;
}

export async function addFeed(url: string) {
  const response = await api.post("/api/feeds/", { url });
  return response.data;
}