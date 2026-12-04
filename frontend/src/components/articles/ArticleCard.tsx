
import { ExternalLink, Bookmark } from "lucide-react";
import DOMPurify from "dompurify";

import type { Article } from "../../types/article";

interface ArticleCardProps {
  article: Article;

  isFavorite: boolean;

  onToggleFavorite: (articleId: string) => void;

  favoriteDisabled?: boolean;
}

function formatDate(date: string) {
  const parsedDate = new Date(date);

  if (Number.isNaN(parsedDate.getTime())) {
    return date;
  }

  return new Intl.DateTimeFormat("ru-RU", {
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit"
  }).format(parsedDate);
}

export default function ArticleCard({
  article,
  isFavorite,
  onToggleFavorite,
  favoriteDisabled = false
}: ArticleCardProps) {

  const summary = article.summary
    ? DOMPurify.sanitize(article.summary, {
        ALLOWED_TAGS: [],
        ALLOWED_ATTR: []
      }).trim()
    : "";

  return (
    <article className="article-card">

      {/* Источник и дата */}

      <div className="article-top">

        <div className="article-source">
          {article.feed?.title || "Неизвестный источник"}
        </div>

        <time
          className="article-date"
          dateTime={article.published_at}
        >
          {formatDate(article.published_at)}
        </time>

      </div>

      {/* Заголовок */}

      <h2 className="article-title">
        {article.title}
      </h2>

      {/* Описание */}

      <p className="article-summary">
        {summary || "Описание отсутствует."}
      </p>

      {/* Темы */}

      {article.themes && article.themes.length > 0 && (
        <div className="article-themes">

          {article.themes.map((theme) => (
            <span
              key={theme.id}
              className="article-theme"
            >
              {theme.name}
            </span>
          ))}

        </div>
      )}

      {/* Нижняя панель */}

      <div className="article-bottom">

        <span className="article-source-label">
          Источник: {article.feed?.title || "Неизвестен"}
        </span>

        <div className="article-actions">

          {/* Кнопка избранного */}

          <button
            type="button"
            className={`bookmark-button ${
              isFavorite ? "bookmarked" : ""
            }`}
            onClick={() => onToggleFavorite(article.id)}
            disabled={favoriteDisabled}
            aria-label={
              isFavorite
                ? "Убрать из избранного"
                : "Добавить в избранное"
            }
            aria-pressed={isFavorite}
            title={
              isFavorite
                ? "Убрать из избранного"
                : "Добавить в избранное"
            }
          >
            <Bookmark
              size={19}
              fill={isFavorite ? "currentColor" : "none"}
            />
          </button>

          {/* Переход к оригиналу */}

          <a
            href={article.link}
            target="_blank"
            rel="noopener noreferrer"
            className="article-read-link"
          >
            Читать оригинал
            <ExternalLink size={16} />
          </a>

        </div>

      </div>

    </article>
  );
}
