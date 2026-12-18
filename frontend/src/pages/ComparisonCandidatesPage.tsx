import { useState } from "react";

import {
  Link,
} from "react-router-dom";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import axios from "axios";

import {
  ArrowLeft,
  ArrowRight,
  Check,
  ExternalLink,
  FileText,
  Link as LinkIcon,
  Newspaper,
  RefreshCw,
  X,
} from "lucide-react";

import {
  getMatchCandidates,
  reviewMatchCandidate,
} from "../api/comparison";

import type {
  CandidateArticle,
  MatchCandidate,
  MatchReviewStatus,
} from "../types/comparison";

import "./candidates.css";
import "./compare.css";


const PAGE_SIZE = 12;

type StatusFilter = MatchReviewStatus | "all";

type ReviewAction = Exclude<MatchReviewStatus, "pending">;


/**
 * Форматирование даты.
 */
function formatDate(value: string | null): string {
  if (!value) {
    return "Дата не указана";
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Дата не указана";
  }

  return new Intl.DateTimeFormat("ru-RU", {
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}


/**
 * Форматирование разницы во времени публикаций.
 */
function formatHoursDifference(
  value: number | null,
): string {
  if (value === null) {
    return "Неизвестно";
  }

  const totalMinutes = Math.round(value * 60);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;

  if (hours === 0) {
    return `${minutes} мин.`;
  }

  if (minutes === 0) {
    return `${hours} ч.`;
  }

  return `${hours} ч. ${minutes} мин.`;
}


/**
 * Преобразование балла в проценты.
 */
function formatScore(value: number | null): string {
  if (value === null) {
    return "—";
  }

  return `${(value * 100).toFixed(1)}%`;
}


/**
 * Текстовое название статуса.
 */
function getStatusLabel(
  status: MatchReviewStatus,
): string {
  const labels: Record<MatchReviewStatus, string> = {
    pending: "Ожидает проверки",
    accepted: "Одно событие",
    related: "Связанные материалы",
    rejected: "Отклонено",
  };

  return labels[status];
}


/**
 * Сообщение об ошибке API.
 */
function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;

    if (typeof detail === "string") {
      return detail;
    }

    return error.message || "Ошибка при обращении к серверу";
  }

  if (error instanceof Error) {
    return error.message;
  }

  return "Произошла неизвестная ошибка";
}


/**
 * Карточка одной публикации.
 */
function CandidateArticleCard({
  article,
  label,
}: {
  article: CandidateArticle;
  label: string;
}) {
  return (
    <article className="candidate-article">

      <div className="candidate-article-label">
        <Newspaper size={16} />
        {label}
      </div>

      <div className="candidate-source">
        {article.feed?.title ?? "Неизвестный источник"}
      </div>

      <h3>{article.title}</h3>

      <div className="candidate-date">
        {formatDate(article.published_at)}
      </div>

      <p className="candidate-summary">
        {article.summary ||
          "Описание публикации отсутствует."}
      </p>

      <div className="candidate-article-themes">
        {article.themes?.map((theme) => (
          <span key={theme.id}>
            {theme.name}
          </span>
        ))}
      </div>

      <a
        href={article.link}
        target="_blank"
        rel="noopener noreferrer"
        className="candidate-original-link"
      >
        Читать оригинал
        <ExternalLink size={15} />
      </a>

    </article>
  );
}


/**
 * Карточка кандидата на совпадение.
 */
function CandidateCard({
  candidate,
  onReview,
  isReviewing,
}: {
  candidate: MatchCandidate;
  onReview: (
    candidateId: string,
    status: ReviewAction,
  ) => void;
  isReviewing: boolean;
}) {
  const isPending = candidate.review_status === "pending";

  return (
    <article className="candidate-card">

      <div className="candidate-card-header">

        <div>
          <span className="candidate-overline">
            КАНДИДАТ НА СОВПАДЕНИЕ
          </span>

          <div className="candidate-status">
            <span
              className={`candidate-status-dot status-${candidate.review_status}`}
            />

            {getStatusLabel(candidate.review_status)}
          </div>
        </div>

        <div className="candidate-score">
          <strong>
            {formatScore(candidate.score)}
          </strong>

          <span>Общая оценка</span>
        </div>

      </div>

      <div className="candidate-articles">

        <CandidateArticleCard
          article={candidate.article_a}
          label="Публикация A"
        />

        <div className="candidate-versus">
          <span>VS</span>
        </div>

        <CandidateArticleCard
          article={candidate.article_b}
          label="Публикация B"
        />

      </div>

      <div className="candidate-analysis">

        <div className="candidate-analysis-header">
          <FileText size={17} />
          Показатели сопоставления
        </div>

        <div className="candidate-metrics">

          <div>
            <span>Текстовое сходство</span>
            <strong>{formatScore(candidate.text_score)}</strong>
          </div>

          <div>
            <span>Заголовки</span>
            <strong>{formatScore(candidate.title_score)}</strong>
          </div>

          <div>
            <span>Описания</span>
            <strong>{formatScore(candidate.summary_score)}</strong>
          </div>

          <div>
            <span>Общие темы</span>
            <strong>{formatScore(candidate.theme_score)}</strong>
          </div>

          <div>
            <span>Время публикаций</span>
            <strong>{formatScore(candidate.time_score)}</strong>
          </div>

          <div>
            <span>Разница во времени</span>
            <strong>
              {formatHoursDifference(candidate.hours_difference)}
            </strong>
          </div>

        </div>

        {candidate.shared_themes.length > 0 && (
          <div className="candidate-shared-themes">
            <span>Общие темы:</span>

            {candidate.shared_themes.map((theme) => (
              <span
                className="candidate-theme"
                key={theme}
              >
                {theme}
              </span>
            ))}
          </div>
        )}

      </div>

      {candidate.event_id && (
        <div className="candidate-event-link">
          <Link to={`/compare/${candidate.event_id}`}>
            Открыть связанное событие
            <ArrowRight size={15} />
          </Link>
        </div>
      )}

      {isPending && (
        <div className="candidate-actions">

          <button
            className="candidate-action candidate-action-accept"
            disabled={isReviewing}
            onClick={() =>
              onReview(candidate.id, "accepted")
            }
          >
            <Check size={17} />
            Одно событие
          </button>

          <button
            className="candidate-action candidate-action-related"
            disabled={isReviewing}
            onClick={() =>
              onReview(candidate.id, "related")
            }
          >
            <LinkIcon size={17} />
            Связанные
          </button>

          <button
            className="candidate-action candidate-action-reject"
            disabled={isReviewing}
            onClick={() =>
              onReview(candidate.id, "rejected")
            }
          >
            <X size={17} />
            Отклонить
          </button>

        </div>
      )}

    </article>
  );
}


/**
 * Страница проверки кандидатов.
 */
export default function ComparisonCandidatesPage() {
  const queryClient = useQueryClient();

  const [status, setStatus] = useState<StatusFilter>("pending");
  const [page, setPage] = useState(1);
  const [successMessage, setSuccessMessage] = useState("");

  const candidatesQuery = useQuery({
    queryKey: [
      "comparison-candidates",
      status,
      page,
    ],

    queryFn: () =>
      getMatchCandidates({
        page,
        limit: PAGE_SIZE,
        review_status: status === "all"
          ? undefined
          : status,
      }),

    staleTime: 15_000,
  });

  const reviewMutation = useMutation({
    mutationFn: ({
      candidateId,
      reviewStatus,
    }: {
      candidateId: string;
      reviewStatus: ReviewAction;
    }) =>
      reviewMatchCandidate(candidateId, reviewStatus),

    onSuccess: async (_, variables) => {
      const labels: Record<ReviewAction, string> = {
        accepted: "Совпадение подтверждено. Новостное событие создано.",
        related: "Материалы отмечены как связанные.",
        rejected: "Совпадение отклонено.",
      };

      setSuccessMessage(labels[variables.reviewStatus]);

      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["comparison-candidates"],
        }),

        queryClient.invalidateQueries({
          queryKey: ["events"],
        }),

        queryClient.invalidateQueries({
          queryKey: ["event"],
        }),
      ]);
    },
  });

  const candidates = candidatesQuery.data?.data ?? [];
  const total = candidatesQuery.data?.total ?? 0;

  const totalPages = Math.max(
    1,
    Math.ceil(total / PAGE_SIZE),
  );

  function handleStatusChange(value: StatusFilter) {
    setStatus(value);
    setPage(1);
    setSuccessMessage("");
  }

  function handleReview(
    candidateId: string,
    reviewStatus: ReviewAction,
  ) {
    setSuccessMessage("");

    reviewMutation.mutate({
      candidateId,
      reviewStatus,
    });
  }

  return (
    <div className="candidates-page">

      <Link
        to="/compare"
        className="candidates-back-link"
      >
        <ArrowLeft size={17} />
        К новостным событиям
      </Link>

      <header className="candidates-header">

        <div>
          <span className="compare-overline">
            MEWS-NEWS / МОДЕРАЦИЯ
          </span>

          <h1>Проверка совпадений</h1>

          <p>
            Проверяй публикации, которые алгоритм
            считает освещением одного события.
          </p>
        </div>

        <div className="candidates-header-icon">
          <Newspaper size={34} />
        </div>

      </header>

      <section className="candidates-toolbar">

        <div>
          <h2>Кандидаты</h2>

          <span>
            Найдено: {total}
          </span>
        </div>

        <div className="candidates-toolbar-actions">

          <select
            value={status}
            onChange={(event) =>
              handleStatusChange(
                event.target.value as StatusFilter,
              )
            }
            aria-label="Фильтр по статусу"
          >
            <option value="pending">
              Ожидают проверки
            </option>

            <option value="accepted">
              Подтверждённые
            </option>

            <option value="related">
              Связанные
            </option>

            <option value="rejected">
              Отклонённые
            </option>

            <option value="all">
              Все статусы
            </option>
          </select>

          <button
            className="candidates-refresh"
            onClick={() => candidatesQuery.refetch()}
            disabled={candidatesQuery.isFetching}
            title="Обновить очередь"
          >
            <RefreshCw
              size={17}
              className={
                candidatesQuery.isFetching
                  ? "refresh-spinning"
                  : ""
              }
            />
          </button>

        </div>

      </section>

      {successMessage && (
        <div className="candidates-success">
          <Check size={17} />
          {successMessage}
        </div>
      )}

      {reviewMutation.isError && (
        <div className="candidates-error">
          <strong>Не удалось обработать кандидата</strong>

          <p>
            {getErrorMessage(reviewMutation.error)}
          </p>
        </div>
      )}

      {candidatesQuery.isLoading && (
        <div className="candidates-message">
          Загружаем кандидатов...
        </div>
      )}

      {candidatesQuery.isError && (
        <div className="candidates-error">

          <strong>
            Не удалось загрузить кандидатов
          </strong>

          <p>
            {getErrorMessage(candidatesQuery.error)}
          </p>

          <button
            onClick={() => candidatesQuery.refetch()}
          >
            Попробовать снова
          </button>

        </div>
      )}

      {!candidatesQuery.isLoading &&
        !candidatesQuery.isError &&
        candidates.length === 0 && (
          <div className="candidates-empty">

            <Check size={38} />

            <h3>
              {status === "pending"
                ? "Нет кандидатов, ожидающих проверки"
                : "Кандидаты не найдены"}
            </h3>

            <p>
              {status === "pending"
                ? "Все найденные совпадения уже обработаны. Новые кандидаты появятся здесь после очередного запуска сопоставления."
                : "Для выбранного фильтра пока нет записей."}
            </p>

            {status === "pending" && (
              <button
                onClick={() => handleStatusChange("all")}
              >
                Посмотреть историю проверки
              </button>
            )}

          </div>
        )}

      {!candidatesQuery.isLoading &&
        !candidatesQuery.isError &&
        candidates.length > 0 && (
          <>

            <div className="candidates-list">

              {candidates.map((candidate: MatchCandidate) => (
                <CandidateCard
                  key={candidate.id}
                  candidate={candidate}
                  onReview={handleReview}
                  isReviewing={
                    reviewMutation.isPending &&
                    reviewMutation.variables?.candidateId === candidate.id
                  }
                />
              ))}

            </div>

            {totalPages > 1 && (
              <div className="candidates-pagination">

                <button
                  disabled={page <= 1}
                  onClick={() =>
                    setPage((current) => current - 1)
                  }
                >
                  <ArrowLeft size={16} />
                  Назад
                </button>

                <span>
                  Страница {page} из {totalPages}
                </span>

                <button
                  disabled={page >= totalPages}
                  onClick={() =>
                    setPage((current) => current + 1)
                  }
                >
                  Далее
                  <ArrowRight size={16} />
                </button>

              </div>
            )}

          </>
        )}

    </div>
  );
}