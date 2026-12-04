import { api } from "./client";

import type { FeedResponse } from "../types/article";

export async function getMyFeed(
  page: number = 1,
  size: number = 10,
  q: string = ""
): Promise<FeedResponse> {

  const response = await api.get<FeedResponse>(
    "/api/articles/my-feed",
    {
      params: {
        page,
        size,
        ...(q.trim() ? { q: q.trim() } : {})
      }
    }
  );

  return response.data;
}