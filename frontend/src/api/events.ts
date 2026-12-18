import { api } from "./client";

import type {
  EventsResponse,
  EventDetails,
  GetEventsParams,
} from "../types/events";

/**
 * Получение списка новостных событий.
 */
export async function getEvents(
  params: GetEventsParams = {},
): Promise<EventsResponse> {
  const response = await api.get<EventsResponse>("/api/events/", {
    params: {
      page: params.page ?? 1,
      limit: params.limit ?? 12,
      ...(params.q?.trim() ? { q: params.q.trim() } : {}),
      ...(params.theme_id ? { theme_id: params.theme_id } : {}),
    },
  });

  return response.data;
}

/**
 * Получение подробной информации о событии.
 */
export async function getEventDetails(
  eventId: string,
): Promise<EventDetails> {
  const response = await api.get<EventDetails>(
    `/api/events/${eventId}`,
  );

  return response.data;
}