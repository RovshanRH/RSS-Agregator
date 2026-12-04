
import { useLocation, useNavigate } from "react-router-dom";

import { LogOut } from "lucide-react";

import { logout } from "../../api/auth";

const pageTitles: Record<string, string> = {
  "/feed": "Новостная лента",
  "/favorites": "Избранное",
  "/topics": "Мои темы",
  "/sources": "Источники",
  "/compare": "Сравнение новостей",
  "/profile": "Мой профиль"
};

export default function Header() {
  const location = useLocation();
  const navigate = useNavigate();

  const title =
    pageTitles[location.pathname] || "Mews-News";

  const handleLogout = async () => {
    try {
      await logout();
    } catch (error) {
      console.error("Ошибка выхода:", error);
    } finally {
      navigate("/login", { replace: true });
    }
  };

  return (
    <header className="header">

      <div className="header-title">
        <h1>{title}</h1>

        <p>
          Ваш персональный новостной агрегатор
        </p>
      </div>

      <div className="header-actions">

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
