
import { ExternalLink } from "lucide-react";
import DOMPurify from "dompurify";

import type { Article } from "../../types/article";

interface ArticleCardProps {
  article: Article;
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
  article
}: ArticleCardProps) {

  // RSS может содержать HTML внутри summary.
  // Удаляем все HTML-теги и выводим обычный текст.
  const summary = article.summary
    ? DOMPurify.sanitize(article.summary, {
        ALLOWED_TAGS: [],
        ALLOWED_ATTR: []
      }).trim()
    : "";

  return (
    <article className="article-card">

      {/* Верхняя часть карточки */}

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

      {/* Нижняя часть */}

      <div className="article-bottom">

        <span className="article-source-label">
          Источник: {article.feed?.title || "Неизвестен"}
        </span>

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

    </article>
  );
}
