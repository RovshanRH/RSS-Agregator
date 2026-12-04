
import { useState } from "react";
import {
  useQuery,
  useMutation,
  useQueryClient
} from "@tanstack/react-query";
import axios from "axios";
import { Search, Plus, Rss, Check } from "lucide-react";

import {
  getMyFeeds,
  addFeed,
  unsubscribeFromFeed
} from "../api/feed";

import "./sources.css";

export default function SourcesPage() {
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [url, setUrl] = useState("");

  const {
    data: feeds = [],
    isLoading,
    isError
  } = useQuery({
    queryKey: ["my-feeds"],
    queryFn: getMyFeeds
  });

  const addMutation = useMutation({
    mutationFn: addFeed,
    onSuccess: async () => {
      setUrl("");

      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["my-feeds"]
        }),
        queryClient.invalidateQueries({
          queryKey: ["my-feed"]
        })
      ]);
    }
  });

  const unsubscribeMutation = useMutation({
    mutationFn: unsubscribeFromFeed,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["my-feeds"]
        }),
        queryClient.invalidateQueries({
          queryKey: ["my-feed"]
        })
      ]);
    }
  });

  const filteredFeeds = feeds.filter((feed) =>
    feed.title.toLowerCase().includes(search.toLowerCase())
  );

  const error =
    addMutation.error || unsubscribeMutation.error;

  const errorMessage = axios.isAxiosError(error)
    ? error.response?.data?.detail || "Произошла ошибка"
    : "Не удалось выполнить операцию";

  if (isLoading) {
    return (
      <div className="sources-message">
        Загружаем источники...
      </div>
    );
  }

  if (isError) {
    return (
      <div className="sources-message sources-error">
        Не удалось загрузить источники.

        <button
          type="button"
          onClick={() =>
            queryClient.invalidateQueries({
              queryKey: ["my-feeds"]
            })
          }
        >
          Повторить
        </button>
      </div>
    );
  }

  return (
    <div className="sources-page">

      <div className="sources-heading">
        <div>
          <h2>Мои источники</h2>
          <p>
            Добавляй RSS-ленты и управляй источниками,
            из которых поступают новости.
          </p>
        </div>

        <div className="sources-counter">
          Источников: {feeds.length}
        </div>
      </div>

      <form
        className="sources-add-form"
        onSubmit={(event) => {
          event.preventDefault();

          if (url.trim()) {
            addMutation.mutate(url.trim());
          }
        }}
      >
        <div className="sources-input">
          <Rss size={19} />

          <input
            type="url"
            placeholder="Вставь ссылку на RSS-ленту..."
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            required
          />
        </div>

        <button
          type="submit"
          disabled={addMutation.isPending}
        >
          <Plus size={18} />
          {addMutation.isPending
            ? "Добавление..."
            : "Добавить источник"}
        </button>
      </form>

      {addMutation.isError || unsubscribeMutation.isError ? (
        <div className="sources-error">
          {errorMessage}
        </div>
      ) : null}

      {addMutation.isSuccess && (
        <div className="sources-success">
          Источник успешно добавлен!
        </div>
      )}

      <div className="sources-search">
        <Search size={19} />

        <input
          type="search"
          placeholder="Найти источник..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>

      {filteredFeeds.length === 0 ? (
        <div className="sources-message">
          {feeds.length === 0
            ? "У тебя пока нет источников. Добавь первую RSS-ленту!"
            : "Источники не найдены."}
        </div>
      ) : (
        <div className="sources-grid">
          {filteredFeeds.map((feed) => (
            <article className="source-card" key={feed.id}>

              <div className="source-card-top">
                <div className="source-icon">
                  <Rss size={24} />
                </div>

                <span className="source-check">
                  <Check size={17} />
                </span>
              </div>

              <h3>{feed.title}</h3>

              <p className="source-description">
                {feed.description || "Описание отсутствует."}
              </p>

              <a
                className="source-link"
                href={feed.url}
                target="_blank"
                rel="noreferrer"
              >
                Открыть RSS
              </a>

              <button
                type="button"
                className="source-unsubscribe"
                disabled={unsubscribeMutation.isPending}
                onClick={() =>
                  unsubscribeMutation.mutate(feed.id)
                }
              >
                Отписаться
              </button>

            </article>
          ))}
        </div>
      )}
    </div>
  );
}
