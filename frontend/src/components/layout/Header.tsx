
import { useLocation, useNavigate } from "react-router-dom";

import { LogOut } from "lucide-react";

import { useAuth } from "../../context/useAuth";

import "./layout.css";

const pageTitles: Record<string, string> = {
  "/feed": "Новостная лента",
  "/favorites": "Избранное",
  "/topics": "Мои темы",
  "/sources": "Источники",
  "/compare": "Сравнение новостей",
  "/compare/candidates": "Модерация совпадений",
  "/profile": "Мой профиль",
};

export default function Header() {
  const location = useLocation();
  const navigate = useNavigate();

  const { user, logout } = useAuth();

  const title =
    pageTitles[location.pathname] || "Mews-News";

  async function handleLogout() {
    await logout();

    navigate("/login", {
      replace: true
    });
  }

  return (
    <header className="header">

      <div className="header-title">
        <h1>{title}</h1>

        <p>
          Персональный новостной агрегатор
        </p>
      </div>

      <div className="header-actions">

        {user && (
          <span className="header-user">
            {user.email}
          </span>
        )}

        <button
          className="logout-button"
          onClick={handleLogout}
        >
          <LogOut size={18} />
          <span>Выйти</span>
        </button>

      </div>

    </header>
  );
}
