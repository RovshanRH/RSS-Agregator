import { api } from "./client";

import type {
  MatchCandidate,
  MatchCandidatesResponse,
  GetMatchCandidatesParams,
  MatchReviewStatus,
} from "../types/comparison";

/**
 * Получение списка кандидатов на совпадение.
 *
 * Если review_status не указан, сервер возвращает
 * кандидатов всех статусов.
 */
export async function getMatchCandidates(
  params: GetMatchCandidatesParams = {},
): Promise<MatchCandidatesResponse> {
  const response = await api.get<MatchCandidatesResponse>(
    "/api/comparison/candidates",
    {
      params: {
        page: params.page ?? 1,
        limit: params.limit ?? 12,
        ...(params.review_status
          ? { review_status: params.review_status }
          : {}),
      },
    },
  );

  return response.data;
}


/**
 * Подтверждение или отклонение совпадения.
 */
export async function reviewMatchCandidate(
  candidateId: string,
  reviewStatus: Exclude<MatchReviewStatus, "pending">,
): Promise<MatchCandidate> {
  const response = await api.post<MatchCandidate>(
    `/api/comparison/candidates/${candidateId}/review`,
    {
      review_status: reviewStatus,
    },
  );

  return response.data;
}
