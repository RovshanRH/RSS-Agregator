
import type { Article } from "../../types/article";

import ArticleCard from "./ArticleCard";

interface ArticleListProps {
  articles: Article[];

  favoriteIds: Set<string>;

  onToggleFavorite: (articleId: string) => void;

  favoriteDisabled?: boolean;
}

export default function ArticleList({
  articles,
  favoriteIds,
  onToggleFavorite,
  favoriteDisabled = false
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
          isFavorite={favoriteIds.has(article.id)}
          onToggleFavorite={onToggleFavorite}
          favoriteDisabled={favoriteDisabled}
        />
      ))}

    </div>
  );
}
