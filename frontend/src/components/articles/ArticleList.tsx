import type { Article } from "../../types/article";

import ArticleCard from "./ArticleCard";

interface ArticleListProps {
  articles: Article[];
}

export default function ArticleList({
  articles
}: ArticleListProps) {
  if (articles.length === 0) {
    return (
      <div className="empty-news">
        <h3>Новости не найдены</h3>

        <p>
          Попробуй изменить поисковый запрос
          или выбрать другие темы и источники.
        </p>
      </div>
    );
  }

  return (
    <div className="article-list">

      {articles.map((article) => (
        <ArticleCard
          key={article.id}
          article={article}
        />
      ))}

    </div>
  );
}