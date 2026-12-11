import { useQuery } from "@tanstack/react-query";
import {
  UserRound,
  Mail,
  CalendarDays,
  Rss,
  Tags,
  Heart,
  RefreshCw,
} from "lucide-react";
import { getMyProfile } from "../api/users";
import { getMySources } from "../api/feed";
import { getMyThemes } from "../api/themes";
import { getFavorites } from "../api/favorites";
import "./profile.css";

async function getProfileSummary() {
  const [profile, sources, themes, favorites] = await Promise.all([
    getMyProfile(),
    getMySources(1, 1),
    getMyThemes(1, 1),
    getFavorites(1, 1),
  ]);

  return {
    ...profile,
    subscriptions_count: sources.total,
    themes_count: themes.total,
    favorites_count: favorites.total,
  };
}

export default function ProfilePage() {
  const { data: profile, isLoading, isError, refetch } = useQuery({
    queryKey: ["my-profile"],
    queryFn: getProfileSummary,
  });

  const registrationDate = profile
    ? new Date(profile.createdAt).toLocaleDateString("ru-RU", {
        day: "numeric",
        month: "long",
        year: "numeric",
      })
    : "";

  if (isLoading) {
    return <div className="profile-message">Загружаем профиль...</div>;
  }

  if (isError) {
    return (
      <div className="profile-message profile-error">
        <p>Не удалось загрузить профиль.</p>
        <button type="button" onClick={() => refetch()}>
          <RefreshCw size={17} />
          Повторить
        </button>
      </div>
    );
  }

  if (!profile) {
    return <div className="profile-message">Данные профиля не найдены.</div>;
  }

  return (
    <div className="profile-page">
      <div className="profile-heading">
        <h2>Мой профиль</h2>
        <p>
          Информация о твоём аккаунте и активности в новостном агрегаторе.
        </p>
      </div>

      <section className="profile-card">
        <div className="profile-user">
          <div className="profile-avatar">
            <UserRound size={38} />
          </div>
          <div className="profile-user-info">
            <h3>{profile.name || "Мой аккаунт"}</h3>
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

      <section className="profile-statistics">
        <h3>Моя активность</h3>
        <div className="profile-stats-grid">
          <div className="profile-stat-card">
            <div className="profile-stat-icon"><Rss size={25} /></div>
            <div className="profile-stat-value">{profile.subscriptions_count}</div>
            <div className="profile-stat-label">Источников</div>
          </div>
          <div className="profile-stat-card">
            <div className="profile-stat-icon"><Tags size={25} /></div>
            <div className="profile-stat-value">{profile.themes_count}</div>
            <div className="profile-stat-label">Тем</div>
          </div>
          <div className="profile-stat-card">
            <div className="profile-stat-icon"><Heart size={25} /></div>
            <div className="profile-stat-value">{profile.favorites_count}</div>
            <div className="profile-stat-label">Избранных статей</div>
          </div>
        </div>
      </section>
    </div>
  );
}
