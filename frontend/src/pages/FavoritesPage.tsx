
import {
  useMutation,
  useQuery,
  useQueryClient
} from "@tanstack/react-query";

import { Bookmark, ExternalLink, Trash2 } from "lucide-react";

import DOMPurify from "dompurify";

import {
  getFavorites,
  removeFromFavorites
} from "../api/favorites";

import "./favorites.css";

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

export default function FavoritesPage() {

  const queryClient = useQueryClient();

  // Получаем избранные статьи
  const {
    data: favorites = [],
    isLoading,
    isError
  } = useQuery({
    queryKey: ["favorites", 1, 100],
    queryFn: () => getFavorites(1, 100)
  });

  // Удаление статьи из избранного
  const removeMutation = useMutation({

    mutationFn: (articleId: string) =>
      removeFromFavorites(articleId),

    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["favorites"]
        }),

        queryClient.invalidateQueries({
          queryKey: ["my-feed"]
        })
      ]);
    }

  });

  // Загрузка
  if (isLoading) {
    return (
      <div className="favorites-message">
        Загружаем избранное...
      </div>
    );
  }

  // Ошибка
  if (isError) {
    return (
      <div className="favorites-message favorites-error">
        Не удалось загрузить избранное.
      </div>
    );
  }

  return (
    <div className="favorites-page">

      {/* Заголовок */}

      <div className="favorites-heading">

        <div>
          <h2>Избранное</h2>

          <p>
            Здесь собраны статьи, которые ты сохранил.
          </p>
        </div>

        <div className="favorites-count">
          Сохранено: {favorites.length}
        </div>

      </div>

      {/* Ошибка удаления */}

      {removeMutation.isError && (
        <p className="favorites-error">
          Не удалось удалить статью из избранного.
        </p>
      )}

      {/* Пустое избранное */}

      {favorites.length === 0 ? (

        <div className="favorites-empty">

          <Bookmark size={42} />

          <h3>Пока ничего не сохранено</h3>

          <p>
            Добавляй интересные публикации в избранное
            прямо из новостной ленты.
          </p>

        </div>

      ) : (

        /* Список сохранённых статей */

        <div className="favorites-list">

          {favorites.map((favorite) => {

            const summary = favorite.summary
              ? DOMPurify.sanitize(favorite.summary, {
                  ALLOWED_TAGS: [],
                  ALLOWED_ATTR: []
                }).trim()
              : "";

            return (
              <article
                className="favorite-card"
                key={favorite.article_id}
              >

                <div className="favorite-top">

                  <span className="favorite-source">
                    {favorite.feed_title || "Неизвестный источник"}
                  </span>

                  <span className="favorite-date">
                    {formatDate(favorite.published_at)}
                  </span>

                </div>

                <h3 className="favorite-title">
                  {favorite.title}
                </h3>

                <p className="favorite-summary">
                  {summary || "Описание отсутствует."}
                </p>

                <div className="favorite-bottom">

                  <a
                    href={favorite.link}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="article-read-link"
                  >
                    Читать оригинал
                    <ExternalLink size={16} />
                  </a>

                  <button
                    type="button"
                    className="favorite-remove"
                    onClick={() =>
                      removeMutation.mutate(favorite.article_id)
                    }
                    disabled={removeMutation.isPending}
                  >
                    <Trash2 size={16} />
                    Убрать из избранного
                  </button>

                </div>

              </article>
            );
          })}

        </div>

      )}

    </div>
  );
}
