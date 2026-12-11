import { useState } from "react";
import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import axios from "axios";
import { Search, Plus, Rss, Check } from "lucide-react";
import {
  getAvailableSources,
  getMySources,
  addFeed,
  subscribeToSource,
  unsubscribeFromFeed,
} from "../api/feed";
import { useAuth } from "../context/useAuth";
import "./sources.css";

export default function SourcesPage() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [search, setSearch] = useState("");
  const [url, setUrl] = useState("");

  const {
    data: availablePage,
    isLoading: availableLoading,
    isError: availableError,
  } = useQuery({
    queryKey: ["available-sources", search],
    queryFn: () => getAvailableSources(1, 100, search),
  });

  const {
    data: mySourcesPage,
    isLoading: mySourcesLoading,
    isError: mySourcesError,
  } = useQuery({
    queryKey: ["my-sources"],
    queryFn: () => getMySources(1, 100),
  });

  const feeds = availablePage?.data ?? [];
  const myFeeds = mySourcesPage?.data ?? [];
  const subscribedIds = new Set(myFeeds.map((feed) => feed.id));

  const subscriptionMutation = useMutation({
    mutationFn: ({
      sourceId,
      isSubscribed,
    }: {
      sourceId: string;
      isSubscribed: boolean;
    }) => isSubscribed
      ? unsubscribeFromFeed(sourceId)
      : subscribeToSource(sourceId),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["my-sources"] }),
        queryClient.invalidateQueries({ queryKey: ["my-feed"] }),
        queryClient.invalidateQueries({ queryKey: ["my-profile"] }),
      ]);
    },
  });

  const addMutation = useMutation({
    mutationFn: async (rssUrl: string) => {
      const result = await addFeed(rssUrl);
      await subscribeToSource(result.source.id);
      return result;
    },
    onSuccess: async () => {
      setUrl("");
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["available-sources"] }),
        queryClient.invalidateQueries({ queryKey: ["my-sources"] }),
        queryClient.invalidateQueries({ queryKey: ["my-feed"] }),
      ]);
    },
  });

  const mutationError = addMutation.error ?? subscriptionMutation.error;
  const errorMessage = axios.isAxiosError(mutationError)
    ? mutationError.response?.data?.detail ?? "Не удалось выполнить операцию"
    : "Не удалось выполнить операцию";

  if (availableLoading || mySourcesLoading) {
    return <div className="sources-message">Загружаем источники...</div>;
  }

  if (availableError || mySourcesError) {
    return (
      <div className="sources-message sources-error">
        Не удалось загрузить источники.
        <button
          type="button"
          onClick={() => {
            void queryClient.invalidateQueries({ queryKey: ["available-sources"] });
            void queryClient.invalidateQueries({ queryKey: ["my-sources"] });
          }}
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
          <h2>Источники новостей</h2>
          <p>
            Найди источник в каталоге и подпишись, чтобы получать его новости.
          </p>
        </div>
        <div className="sources-counter">
          Мои подписки: {mySourcesPage?.total ?? myFeeds.length}
        </div>
      </div>

      {isAdmin ? (
        <form
          className="sources-add-form"
          onSubmit={(event) => {
            event.preventDefault();
            if (url.trim()) addMutation.mutate(url.trim());
          }}
        >
          <div className="sources-input">
            <Rss size={19} />
            <input
              type="url"
              placeholder="Добавить RSS-ленту в общий каталог..."
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              required
            />
          </div>
          <button type="submit" disabled={addMutation.isPending}>
            <Plus size={18} />
            {addMutation.isPending ? "Добавление..." : "Добавить источник"}
          </button>
        </form>
      ) : (
        <p className="sources-message">
          Добавление новых RSS-лент в каталог доступно администраторам.
        </p>
      )}

      {(addMutation.isError || subscriptionMutation.isError) && (
        <div className="sources-error">{errorMessage}</div>
      )}
      {addMutation.isSuccess && (
        <div className="sources-success">Источник добавлен, подписка оформлена.</div>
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

      {feeds.length === 0 ? (
        <div className="sources-message">
          {search
            ? "Источники по запросу не найдены."
            : "В каталоге пока нет источников."}
        </div>
      ) : (
        <div className="sources-grid">
          {feeds.map((feed) => {
            const isSubscribed = subscribedIds.has(feed.id);
            return (
              <article className="source-card" key={feed.id}>
                <div className="source-card-top">
                  <div className="source-icon"><Rss size={24} /></div>
                  {isSubscribed && (
                    <span className="source-check"><Check size={17} /></span>
                  )}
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
                  className={isSubscribed ? "source-unsubscribe" : "source-subscribe"}
                  disabled={subscriptionMutation.isPending}
                  onClick={() => subscriptionMutation.mutate({
                    sourceId: feed.id,
                    isSubscribed,
                  })}
                >
                  {subscriptionMutation.isPending
                    ? "Обработка..."
                    : isSubscribed ? "Отписаться" : "Подписаться"}
                </button>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
