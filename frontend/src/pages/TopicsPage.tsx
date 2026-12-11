import { useState, type ElementType } from "react";
import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import axios from "axios";
import {
  Cpu,
  FlaskConical,
  Trophy,
  Landmark,
  Palette,
  Briefcase,
  BookOpen,
  Globe,
  Check,
  Plus,
  Search,
} from "lucide-react";
import {
  getAllThemes,
  getMyThemes,
  subscribeToTheme,
  unsubscribeFromTheme,
  createTheme,
} from "../api/themes";
import { useAuth } from "../context/useAuth";
import "./topics.css";

const themeIcons: Record<string, ElementType> = {
  "Технологии": Cpu,
  "Наука": FlaskConical,
  "Спорт": Trophy,
  "Политика": Landmark,
  "Культура": Palette,
  "Экономика": Briefcase,
  "Образование": BookOpen,
  "Мир": Globe,
};

export default function TopicsPage() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [search, setSearch] = useState("");
  const [newThemeName, setNewThemeName] = useState("");

  const {
    data: allThemes = [],
    isLoading: themesLoading,
    isError: themesError,
  } = useQuery({
    queryKey: ["themes"],
    queryFn: getAllThemes,
  });

  const {
    data: myThemesPage,
    isLoading: myThemesLoading,
    isError: myThemesError,
  } = useQuery({
    queryKey: ["my-themes"],
    queryFn: () => getMyThemes(1, 100),
  });

  const myThemes = myThemesPage?.data ?? [];
  const subscribedIds = new Set(myThemes.map((theme) => theme.id));

  const subscriptionMutation = useMutation({
    mutationFn: async ({
      themeId,
      isSubscribed,
    }: {
      themeId: string;
      isSubscribed: boolean;
    }) => {
      return isSubscribed
        ? unsubscribeFromTheme(themeId)
        : subscribeToTheme(themeId);
    },
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["my-themes"] }),
        queryClient.invalidateQueries({ queryKey: ["my-feed"] }),
        queryClient.invalidateQueries({ queryKey: ["my-profile"] }),
      ]);
    },
  });

  const createThemeMutation = useMutation({
    mutationFn: createTheme,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["themes"] });
      setNewThemeName("");
    },
  });

  const createThemeErrorMessage = axios.isAxiosError(createThemeMutation.error)
    ? createThemeMutation.error.response?.data?.detail ?? "Не удалось создать тему"
    : "Произошла ошибка при создании темы";

  const subscriptionErrorMessage = axios.isAxiosError(subscriptionMutation.error)
    ? subscriptionMutation.error.response?.data?.detail ?? "Не удалось изменить подписку"
    : "Произошла ошибка при изменении подписки";

  const filteredThemes = allThemes.filter((theme) =>
    theme.name.toLowerCase().includes(search.toLowerCase()),
  );

  if (themesLoading || myThemesLoading) {
    return <div className="topics-message">Загружаем темы...</div>;
  }

  if (themesError || myThemesError) {
    return (
      <div className="topics-message topics-error">
        Не удалось загрузить темы.
        <button
          type="button"
          onClick={() => {
            void queryClient.invalidateQueries({ queryKey: ["themes"] });
            void queryClient.invalidateQueries({ queryKey: ["my-themes"] });
          }}
        >
          Повторить
        </button>
      </div>
    );
  }

  return (
    <div className="topics-page">
      <div className="topics-heading">
        <div>
          <h2>Интересующие темы</h2>
          <p>
            Выбери темы, новости по которым хочешь видеть
            в своей персональной ленте.
          </p>
        </div>
        <div className="topics-counter">
          Подписок: {myThemesPage?.total ?? myThemes.length}
        </div>
      </div>

      {isAdmin ? (
        <form
          className="topic-create-form"
          onSubmit={(event) => {
            event.preventDefault();
            const name = newThemeName.trim();
            if (name.length >= 2) createThemeMutation.mutate({ name });
          }}
        >
          <h3>Создать новую тему</h3>
          <p>Создание общих тем доступно администраторам.</p>
          <label htmlFor="theme-name">Название темы</label>
          <input
            id="theme-name"
            type="text"
            placeholder="Например, Искусственный интеллект"
            value={newThemeName}
            onChange={(event) => setNewThemeName(event.target.value)}
            minLength={2}
            maxLength={100}
            required
          />
          {createThemeMutation.isError && (
            <div className="topics-error">{createThemeErrorMessage}</div>
          )}
          {createThemeMutation.isSuccess && (
            <div className="topic-create-success">Тема успешно создана!</div>
          )}
          <button
            type="submit"
            className="topic-button subscribe"
            disabled={createThemeMutation.isPending || newThemeName.trim().length < 2}
          >
            {createThemeMutation.isPending ? "Создание..." : "Создать тему"}
          </button>
        </form>
      ) : null}

      <div className="topics-search">
        <Search size={19} />
        <input
          type="search"
          placeholder="Найти тему..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>

      {subscriptionMutation.isError && (
        <div className="topics-error">{subscriptionErrorMessage}</div>
      )}

      {filteredThemes.length === 0 ? (
        <div className="topics-message">Темы не найдены.</div>
      ) : (
        <div className="topics-grid">
          {filteredThemes.map((theme) => {
            const isSubscribed = subscribedIds.has(theme.id);
            const Icon = themeIcons[theme.name] || Plus;

            return (
              <article
                className={`topic-card ${isSubscribed ? "subscribed" : ""}`}
                key={theme.id}
              >
                <div className="topic-card-top">
                  <div className="topic-icon"><Icon size={25} /></div>
                  {isSubscribed && (
                    <span className="topic-check"><Check size={17} /></span>
                  )}
                </div>
                <h3>{theme.name}</h3>
                <p>
                  {isSubscribed
                    ? "Новости по этой теме добавляются в твою ленту."
                    : "Подпишись, чтобы видеть новости по этой теме."}
                </p>
                <button
                  type="button"
                  className={`topic-button ${isSubscribed ? "unsubscribe" : "subscribe"}`}
                  disabled={subscriptionMutation.isPending}
                  onClick={() => subscriptionMutation.mutate({
                    themeId: theme.id,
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
