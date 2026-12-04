
import { useEffect, useState } from "react";

import { useQuery } from "@tanstack/react-query";

import { getMyFeed } from "../api/articles";

import SearchBar from "../components/articles/SearchBar";
import ArticleList from "../components/articles/ArticleList";
import Pagination from "../components/articles/Pagination";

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

        <SearchBar
          value={search}
          onChange={setSearch}
        />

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
          <ArticleList articles={data.data} />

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
