import {
  useMemo,
  useState,
  type FormEvent,
} from "react";

import {
  Link,
  useParams,
} from "react-router-dom";

import { useQuery } from "@tanstack/react-query";

import axios from "axios";

import {
  ArrowLeft,
  ArrowRight,
  ExternalLink,
  Newspaper,
  Search,
  X,
  CalendarDays,
  Tag,
  FileText,
  RefreshCw,
} from "lucide-react";

import {
  getEvents,
  getEventDetails,
} from "../api/events";

import type {
  EventListItem,
  EventTheme,
} from "../types/events";

import "./compare.css";


const PAGE_SIZE = 12;


/**
 * Форматирование даты для отображения.
 */
function formatDate(value: string | null): string {
  if (!value) {
    return "Дата события не указана";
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
 * Получение понятного сообщения об ошибке.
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
 * Карточка новостного события.
 */
function EventCard({
  event,
}: {
  event: EventListItem;
}) {
  return (
    <article className="event-card">

      <div className="event-card-top">

        <div className="event-card-icons">
          <Newspaper size={19} />
          <span>Новостное событие</span>
        </div>

        <span className="event-article-count">
          {event.article_count} публикации
        </span>

      </div>

      <Link
        to={`/compare/${event.id}`}
        className="event-card-title"
      >
        {event.title}
      </Link>

      {event.summary && (
        <p className="event-card-summary">
          {event.summary}
        </p>
      )}

      <div className="event-card-themes">

        {event.themes.map((theme) => (
          <span
            key={theme.id}
            className="event-theme"
          >
            <Tag size={12} />
            {theme.name}
          </span>
        ))}

      </div>

      <div className="event-card-bottom">

        <div className="event-card-sources">

          {event.sources.map((source) => (
            <span
              key={source}
              className="event-source"
            >
              {source}
            </span>
          ))}

        </div>

        <Link
          to={`/compare/${event.id}`}
          className="event-open-link"
        >
          Сравнить
          <ArrowRight size={16} />
        </Link>

      </div>

      {event.occurred_at && (
        <div className="event-card-date">
          <CalendarDays size={14} />
          {formatDate(event.occurred_at)}
        </div>
      )}

    </article>
  );
}


/**
 * Список новостных событий.
 */
function EventsList() {
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [themeId, setThemeId] = useState("");
  const [page, setPage] = useState(1);

  // Получаем список событий.
  const eventsQuery = useQuery({
    queryKey: [
      "events",
      page,
      search,
      themeId,
    ],

    queryFn: () =>
      getEvents({
        page,
        limit: PAGE_SIZE,
        q: search,
        theme_id: themeId || undefined,
      }),

    staleTime: 30_000,
  });

  // Получаем темы из первых 100 событий для фильтра.
  const themeOptionsQuery = useQuery({
    queryKey: ["events", "theme-options"],

    queryFn: () =>
      getEvents({
        page: 1,
        limit: 100,
      }),

    staleTime: 5 * 60_000,
  });

  const themes = useMemo(() => {
    const themeMap = new Map<string, EventTheme>();

    for (
      const event of themeOptionsQuery.data?.data ?? []
    ) {
      for (const theme of event.themes) {
        themeMap.set(theme.id, theme);
      }
    }

    return Array.from(themeMap.values()).sort(
      (a, b) => a.name.localeCompare(b.name, "ru"),
    );
  }, [themeOptionsQuery.data]);

  const events = eventsQuery.data?.data ?? [];

  const total = eventsQuery.data?.total ?? 0;

  const totalPages = Math.max(
    1,
    Math.ceil(total / PAGE_SIZE),
  );

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setPage(1);
    setSearch(searchInput.trim());
  }

  function handleThemeChange(value: string) {
    setPage(1);
    setThemeId(value);
  }

  function clearFilters() {
    setSearchInput("");
    setSearch("");
    setThemeId("");
    setPage(1);
  }

  return (
    <div className="compare-page">

      <div className="compare-header">

        <div>
          <span className="compare-overline">
            MEWS-NEWS / АНАЛИТИКА
          </span>

          <h1>Сравнение новостей</h1>

          <p>
            Смотри, как разные СМИ освещают одни
            и те же события.
          </p>
        </div>

        <div className="compare-header-icon">
          <Newspaper size={34} />
        </div>

      </div>

      <div className="compare-toolbar">

        <form
          className="compare-search"
          onSubmit={handleSearch}
        >

          <Search size={19} />

          <input
            type="search"
            value={searchInput}
            onChange={(event) =>
              setSearchInput(event.target.value)
            }
            placeholder="Поиск по событиям..."
            aria-label="Поиск новостных событий"
          />

          {searchInput && (
            <button
              type="button"
              className="search-clear"
              onClick={() => setSearchInput("")}
              aria-label="Очистить поиск"
            >
              <X size={16} />
            </button>
          )}

          <button
            type="submit"
            className="compare-search-button"
          >
            Найти
          </button>

        </form>

        <div className="compare-filters">

          <select
            value={themeId}
            onChange={(event) =>
              handleThemeChange(event.target.value)
            }
            aria-label="Фильтр по теме"
          >
            <option value="">Все темы</option>

            {themes.map((theme) => (
              <option
                key={theme.id}
                value={theme.id}
              >
                {theme.name}
              </option>
            ))}

          </select>

          {(search || themeId) && (
            <button
              className="clear-filters"
              onClick={clearFilters}
            >
              <X size={14} />
              Сбросить
            </button>
          )}

        </div>

      </div>

      <div className="compare-results-header">

        <div>
          <h2>Новостные события</h2>

          <span>
            Найдено событий: {total}
          </span>
        </div>

        <button
          className="refresh-button"
          onClick={() => eventsQuery.refetch()}
          disabled={eventsQuery.isFetching}
          title="Обновить список"
        >
          <RefreshCw
            size={17}
            className={
              eventsQuery.isFetching ? "refresh-spinning" : ""
            }
          />
        </button>

      </div>

      {eventsQuery.isLoading && (
        <div className="compare-message">
          Загружаем новостные события...
        </div>
      )}

      {eventsQuery.isError && (
        <div className="compare-error">
          <strong>Не удалось загрузить события</strong>

          <p>
            {getErrorMessage(eventsQuery.error)}
          </p>

          <button onClick={() => eventsQuery.refetch()}>
            Попробовать снова
          </button>
        </div>
      )}

      {!eventsQuery.isLoading &&
        !eventsQuery.isError &&
        events.length === 0 && (
          <div className="compare-empty">

            <Newspaper size={36} />

            <h3>Новостных событий пока нет</h3>

            <p>
              Здесь будут появляться события,
              подтверждённые системой сравнения новостей.
            </p>

            {(search || themeId) && (
              <button onClick={clearFilters}>
                Сбросить фильтры
              </button>
            )}

          </div>
        )}

      {!eventsQuery.isLoading &&
        !eventsQuery.isError &&
        events.length > 0 && (
          <>
            <div className="events-grid">

              {events.map((event) => (
                <EventCard
                  key={event.id}
                  event={event}
                />
              ))}

            </div>

            {totalPages > 1 && (
              <div className="compare-pagination">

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


/**
 * Подробная информация о новостном событии.
 */
function EventDetailsView({
  eventId,
}: {
  eventId: string;
}) {
  const eventQuery = useQuery({
    queryKey: ["event", eventId],

    queryFn: () =>
      getEventDetails(eventId),

    staleTime: 30_000,
  });

  if (eventQuery.isLoading) {
    return (
      <div className="compare-message">
        Загружаем публикации...
      </div>
    );
  }

  if (eventQuery.isError) {
    return (
      <div className="compare-error">

        <strong>
          Не удалось загрузить новостное событие
        </strong>

        <p>
          {getErrorMessage(eventQuery.error)}
        </p>

        <Link to="/compare">
          Вернуться к списку событий
        </Link>

        <button onClick={() => eventQuery.refetch()}>
          Попробовать снова
        </button>

      </div>
    );
  }

  const event = eventQuery.data;

  if (!event) {
    return null;
  }

  const sortedArticles = [...event.articles].sort(
    (a, b) =>
      new Date(a.published_at).getTime() -
      new Date(b.published_at).getTime(),
  );

  return (
    <div className="compare-page">

      <Link
        to="/compare"
        className="compare-back-link"
      >
        <ArrowLeft size={17} />
        Все новостные события
      </Link>

      <div className="event-details-header">

        <span className="compare-overline">
          НОВОСТНОЕ СОБЫТИЕ
        </span>

        <h1>{event.title}</h1>

        {event.summary && (
          <p>{event.summary}</p>
        )}

        <div className="event-details-meta">

          <span>
            <FileText size={16} />
            {event.article_count} публикации
          </span>

          <span>
            <CalendarDays size={16} />
            {formatDate(event.occurred_at)}
          </span>

        </div>

        <div className="event-card-themes">
          {event.themes.map((theme) => (
            <span
              key={theme.id}
              className="event-theme"
            >
              <Tag size={13} />
              {theme.name}
            </span>
          ))}
        </div>

      </div>

      <div className="event-publications-header">

        <div>
          <h2>Освещение события в СМИ</h2>

          <p>
            Сравни публикации разных новостных источников.
          </p>
        </div>

        <span className="event-publications-count">
          {sortedArticles.length} источника публикаций
        </span>

      </div>

      {sortedArticles.length === 0 ? (
        <div className="compare-empty">
          <Newspaper size={36} />
          <h3>Публикации не найдены</h3>
        </div>
      ) : (
        <div className="event-articles-grid">

          {sortedArticles.map((article) => (
            <article
              key={article.id}
              className="event-article-card"
            >

              <div className="event-article-source">
                <Newspaper size={20} />

                <span>
                  {article.source?.title ?? "Неизвестный источник"}
                </span>
              </div>

              <h3>{article.title}</h3>

              <div className="event-article-date">
                <CalendarDays size={14} />
                {formatDate(article.published_at)}
              </div>

              <div className="event-article-summary">
                {article.summary ||
                  "Описание публикации отсутствует."}
              </div>

              <div className="event-article-themes">
                {article.themes.map((theme) => (
                  <span key={theme.id}>
                    {theme.name}
                  </span>
                ))}
              </div>

              {article.match_score !== null && (
                <div className="event-match-score">
                  Оценка сопоставления:{" "}
                  <strong>
                    {(article.match_score * 100).toFixed(1)}%
                  </strong>
                </div>
              )}

              <a
                href={article.link}
                target="_blank"
                rel="noopener noreferrer"
                className="event-original-link"
              >
                Читать оригинал
                <ExternalLink size={16} />
              </a>

            </article>
          ))}

        </div>
      )}

    </div>
  );
}


/**
 * Главная страница сравнения новостей.
 */
export default function ComparePage() {
  const { eventId } = useParams<{
    eventId: string;
  }>();

  if (eventId) {
    return (
      <EventDetailsView eventId={eventId} />
    );
  }

  return <EventsList />;
}