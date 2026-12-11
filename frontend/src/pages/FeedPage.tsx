
import { useEffect, useMemo, useState } from "react";

import { getMyFeed } from "../api/articles";

import SearchBar from "../components/articles/SearchBar";
import ArticleList from "../components/articles/ArticleList";
import Pagination from "../components/articles/Pagination";

import {
  useQuery,
  useMutation,
  useQueryClient
} from "@tanstack/react-query";

import {
  getFavorites,
  addToFavorites,
  removeFromFavorites
} from "../api/favorites";

import "./feed.css";

export default function FeedPage() {

  // Текущая страница
  const [page, setPage] = useState(1);

  // Количество новостей на одной странице
  const pageSize = 10;

  // Поисковая строка
  const [search, setSearch] = useState("");

  // Поисковый запрос с задержкой
  const [debouncedSearch, setDebouncedSearch] = useState("");


  const queryClient = useQueryClient();

  const [sort, setSort] = useState("datetime_desc");

  // Получаем список избранных статей
  const {
    data: favoritesPage,
    isLoading: favoritesLoading,
    isError: favoritesError
  } = useQuery({
    queryKey: ["favorites", 1, 100],
    queryFn: () => getFavorites(1, 100)
  });

  // Создаём множество ID сохранённых статей
  const favoriteIds = new Set(
    (favoritesPage?.data ?? []).map((favorite) => favorite.article_id)
  );

  // Добавление или удаление из избранного
  const favoriteMutation = useMutation({

    mutationFn: ({
      articleId,
      isFavorite
    }: {
      articleId: string;
      isFavorite: boolean;
    }) => {
      if (isFavorite) {
        return removeFromFavorites(articleId);
      }

      return addToFavorites(articleId);
    },

    // После успешного запроса обновляем данные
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


  // Задержка 400 мс после ввода
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search.trim());
      setPage(1);
    }, 400);

    return () => clearTimeout(timer);
  }, [search]);

  // Получение новостей
  const {
    data,
    isLoading,
    isError,
    error,
    isFetching
  } = useQuery({
    queryKey: [
      "my-feed",
      page,
      pageSize,
      debouncedSearch
    ],

    queryFn: () => getMyFeed(
      page,
      pageSize,
      debouncedSearch
    )
  });

  const sortedArticles = useMemo(() => {
    const articles = [...(data?.data ?? [])];

    switch (sort) {
      case "datetime_asc":
        return articles.sort(
          (a, b) =>
            new Date(a.published_at).getTime() -
            new Date(b.published_at).getTime()
        );

      case "datetime_desc":
      default:
        return articles.sort(
          (a, b) =>
            new Date(b.published_at).getTime() -
            new Date(a.published_at).getTime()
        );
    }
  }, [data?.data, sort]);

  // Количество страниц
  const totalPages = Math.ceil(
    (data?.total || 0) / pageSize
  );

  return (
    <div className="feed-page">

      {/* Заголовок */}

      <div className="feed-heading">

        <div>
          <h2>Последние новости</h2>

          <p>
            Новости из источников, на которые ты подписан
          </p>
        </div>

        {data && (
          <span className="feed-count">
            Найдено: {data.total}
          </span>
        )}

      </div>

      {/* Поиск */}

      <div className="feed-toolbar">
        <SearchBar value={search} onChange={setSearch} />

        <select
          className="feed-sort"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
          aria-label="Сортировка новостей"
        >
          <option value="datetime_desc">Сначала новые</option>
          <option value="datetime_asc">Сначала старые</option>
        </select>
      </div>

      {/* Состояния загрузки и ошибок */}

      {isLoading && (
        <div className="feed-message">
          Загружаем новости...
        </div>
      )}

      {isFetching && !isLoading && (
        <div className="feed-loading-small">
          Обновление ленты...
        </div>
      )}

      {isError && (
        <div className="feed-error">
          <h3>Не удалось загрузить новости</h3>

          <p>
            {error instanceof Error
              ? error.message
              : "Проверь подключение к серверу"}
          </p>
        </div>
      )}

      {/* Список статей */}

      {!isLoading && !isError && data && (
        <>
          {favoritesError && (
            <p className="feed-error">
              Не удалось загрузить информацию об избранном.
              Повторите попытку позже.
            </p>
          )}

          {favoriteMutation.isError && (
            <p className="feed-error">
              Не удалось изменить избранное.
              Попробуйте ещё раз.
            </p>
          )}

          <ArticleList
            articles={sortedArticles}
            favoriteIds={favoriteIds}
            onToggleFavorite={(articleId) => {
              favoriteMutation.mutate({
                articleId,
                isFavorite: favoriteIds.has(articleId)
              });
            }}
            favoriteDisabled={
              favoritesLoading ||
              favoritesError ||
              favoriteMutation.isPending
            }
          />

          <Pagination
            page={data.page}
            totalPages={totalPages}
            onPageChange={setPage}
          />
        </>
      )}

    </div>
  );
}
