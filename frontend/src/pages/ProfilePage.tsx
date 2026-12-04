import {
  useQuery
} from "@tanstack/react-query";

import axios from "axios";

import {
  UserRound,
  Mail,
  CalendarDays,
  Rss,
  Tags,
  Heart,
  RefreshCw
} from "lucide-react";

import { getMyProfile } from "../api/users";

import "./profile.css";


export default function ProfilePage() {

  const {
    data: profile,
    isLoading,
    isError,
    refetch
  } = useQuery({
    queryKey: ["my-profile"],
    queryFn: getMyProfile
  });


  // Форматируем дату регистрации
  const registrationDate = profile
    ? new Date(profile.createdAt).toLocaleDateString("ru-RU", {
        day: "numeric",
        month: "long",
        year: "numeric"
      })
    : "";


  // Загрузка
  if (isLoading) {
    return (
      <div className="profile-message">
        Загружаем профиль...
      </div>
    );
  }


  // Ошибка
  if (isError) {

    const errorMessage = axios.isAxiosError(isError)
      ? "Не удалось загрузить профиль."
      : "Произошла ошибка.";

    return (
      <div className="profile-message profile-error">

        <p>{errorMessage}</p>

        <button
          type="button"
          onClick={() => refetch()}
        >
          <RefreshCw size={17} />
          Повторить
        </button>

      </div>
    );
  }


  if (!profile) {
    return (
      <div className="profile-message">
        Данные профиля не найдены.
      </div>
    );
  }


  return (

    <div className="profile-page">

      {/* Заголовок */}

      <div className="profile-heading">

        <p>
          Информация о твоём аккаунте и активности
          в новостном агрегаторе.
        </p>

      </div>


      {/* Основная информация */}

      <section className="profile-card">

        <div className="profile-user">

          <div className="profile-avatar">
            <UserRound size={38} />
          </div>

          <div className="profile-user-info">

            <h3>Мой аккаунт</h3>

            <div className="profile-email">
              <Mail size={17} />
              <span>{profile.email}</span>
            </div>

          </div>

        </div>


        <div className="profile-registration">

          <CalendarDays size={19} />

          <div>
            <span>Дата регистрации</span>
            <strong>{registrationDate}</strong>
          </div>

        </div>

      </section>


      {/* Статистика */}

      <section className="profile-statistics">

        <h3>Моя активность</h3>

        <div className="profile-stats-grid">

          <div className="profile-stat-card">

            <div className="profile-stat-icon">
              <Rss size={25} />
            </div>

            <div className="profile-stat-value">
              {profile.subscriptions_count}
            </div>

            <div className="profile-stat-label">
              Источников
            </div>

          </div>


          <div className="profile-stat-card">

            <div className="profile-stat-icon">
              <Tags size={25} />
            </div>

            <div className="profile-stat-value">
              {profile.themes_count}
            </div>

            <div className="profile-stat-label">
              Тем
            </div>

          </div>


          <div className="profile-stat-card">

            <div className="profile-stat-icon">
              <Heart size={25} />
            </div>

            <div className="profile-stat-value">
              {profile.favorites_count}
            </div>

            <div className="profile-stat-label">
              Избранных статей
            </div>

          </div>

        </div>

      </section>

    </div>

  );
}