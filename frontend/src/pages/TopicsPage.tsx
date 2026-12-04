
import { useState } from "react";
import type { ElementType } from "react";

import {
  useQuery,
  useMutation,
  useQueryClient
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
  Search
} from "lucide-react";

import {
  getAllThemes,
  getMyThemes,
  subscribeToTheme,
  unsubscribeFromTheme
} from "../api/themes";

import "./topics.css";

// Иконки для известных тем
const themeIcons: Record<string, ElementType> = {
  "Технологии": Cpu,
  "Наука": FlaskConical,
  "Спорт": Trophy,
  "Политика": Landmark,
  "Культура": Palette,
  "Экономика": Briefcase,
  "Образование": BookOpen,
  "Мир": Globe
};

export default function TopicsPage() {

  const queryClient = useQueryClient();

  // Поисковая строка
  const [search, setSearch] = useState("");

  // 1. Загружаем все темы
  const {
    data: allThemes = [],
    isLoading: themesLoading,
    isError: themesError
  } = useQuery({
    queryKey: ["themes"],
    queryFn: getAllThemes
  });

  // 2. Загружаем подписки текущего пользователя
  const {
    data: myThemes = [],
    isLoading: myThemesLoading,
    isError: myThemesError
  } = useQuery({
    queryKey: ["my-themes"],
    queryFn: getMyThemes
  });

  // 3. Формируем множество ID подписанных тем
  const subscribedIds = new Set(
    myThemes.map((theme) => theme.id)
  );

  // 4. Подписка / отписка
  const subscriptionMutation = useMutation({

    mutationFn: async ({
      themeId,
      isSubscribed
    }: {
      themeId: string;
      isSubscribed: boolean;
    }) => {

      if (isSubscribed) {
        return unsubscribeFromTheme(themeId);
      }

      return subscribeToTheme(themeId);
    },

    onSuccess: async () => {

      await Promise.all([

        queryClient.invalidateQueries({
          queryKey: ["my-themes"]
        }),

        // Изменение подписок может повлиять на ленту
        queryClient.invalidateQueries({
          queryKey: ["my-feed"]
        })

      ]);
    }

  });

  // 5. Обработка ошибок
  const mutationError = subscriptionMutation.error;

  const errorMessage = axios.isAxiosError(mutationError)
    ? mutationError.response?.data?.detail ||
      "Не удалось изменить подписку"
    : "Произошла ошибка";

  // 6. Фильтрация тем
  const filteredThemes = allThemes.filter((theme) =>
    theme.name.toLowerCase().includes(search.toLowerCase())
  );

  // 7. Состояние загрузки
  if (themesLoading || myThemesLoading) {
    return (
      <div className="topics-message">
        Загружаем темы...
      </div>
    );
  }

  // 8. Ошибка загрузки
  if (themesError || myThemesError) {
    return (
      <div className="topics-message topics-error">
        Не удалось загрузить темы.

        <button
          type="button"
          onClick={() => {
            queryClient.invalidateQueries({
              queryKey: ["themes"]
            });

            queryClient.invalidateQueries({
              queryKey: ["my-themes"]
            });
          }}
        >
          Повторить
        </button>
      </div>
    );
  }

  return (

    <div className="topics-page">

      {/* Заголовок */}

      <div className="topics-heading">

        <div>
          <h2>Интересующие темы</h2>

          <p>
            Выбери темы, новости по которым хочешь видеть
            в своей персональной ленте.
          </p>
        </div>

        <div className="topics-counter">
          Подписок: {myThemes.length}
        </div>

      </div>


      {/* Поиск */}

      <div className="topics-search">

        <Search size={19} />

        <input
          type="search"
          placeholder="Найти тему..."
          value={search}
          onChange={(event) =>
            setSearch(event.target.value)
          }
        />

      </div>


      {/* Ошибка изменения подписки */}

      {subscriptionMutation.isError && (
        <div className="topics-error">
          {errorMessage}
        </div>
      )}


      {/* Если тем нет */}

      {filteredThemes.length === 0 ? (

        <div className="topics-message">
          Темы не найдены.
        </div>

      ) : (

        <div className="topics-grid">

          {filteredThemes.map((theme) => {

            const isSubscribed =
              subscribedIds.has(theme.id);

            const Icon =
              themeIcons[theme.name] || Plus;

            return (

              <article
                className={`topic-card ${
                  isSubscribed ? "subscribed" : ""
                }`}
                key={theme.id}
              >

                <div className="topic-card-top">

                  <div className="topic-icon">
                    <Icon size={25} />
                  </div>

                  {isSubscribed && (
                    <span className="topic-check">
                      <Check size={17} />
                    </span>
                  )}

                </div>


                <h3>{theme.name}</h3>

                <p>
                  {isSubscribed
                    ? "Новости по этой теме добавляются в твою ленту."
                    : "Подпишись, чтобы видеть новости по этой теме."
                  }
                </p>


                <button
                  type="button"
                  className={`topic-button ${
                    isSubscribed ? "unsubscribe" : "subscribe"
                  }`}
                  disabled={subscriptionMutation.isPending}
                  onClick={() => {
                    subscriptionMutation.mutate({
                      themeId: theme.id,
                      isSubscribed
                    });
                  }}
                >

                  {subscriptionMutation.isPending
                    ? "Обработка..."
                    : isSubscribed
                      ? "Отписаться"
                      : "Подписаться"
                  }

                </button>

              </article>

            );

          })}

        </div>

      )}

    </div>
  );
}
