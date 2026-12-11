
import { NavLink } from "react-router-dom";

import {
  House,
  Newspaper,
  Bookmark,
  Tags,
  Rss,
  Scale,
  UserRound
} from "lucide-react";

import "./layout.css";

const menuItems = [
  {
    title: "Главная",
    path: "/feed",
    icon: House
  },
  {
    title: "Новостная лента",
    path: "/feed",
    icon: Newspaper
  },
  {
    title: "Избранное",
    path: "/favorites",
    icon: Bookmark
  },
  {
    title: "Мои темы",
    path: "/topics",
    icon: Tags
  },
  {
    title: "Источники",
    path: "/sources",
    icon: Rss
  },
  {
    title: "Сравнение новостей",
    path: "/compare",
    icon: Scale
  },
  {
    title: "Профиль",
    path: "/profile",
    icon: UserRound
  }
];

export default function Sidebar() {
  return (
    <aside className="sidebar">

      <div className="sidebar-logo">
        <Newspaper size={28} />

        <span>Mews-News</span>
      </div>

      <div className="sidebar-section">
        <p className="sidebar-label">
          ОСНОВНОЕ МЕНЮ
        </p>

        <nav className="sidebar-nav">

          {menuItems.map((item, index) => {
            const Icon = item.icon;

            return (
              <NavLink
                key={`${item.title}-${index}`}
                to={item.path}
                className={({ isActive }) =>
                  `sidebar-link ${
                    isActive ? "active" : ""
                  }`
                }
                end={item.path === "/feed"}
              >
                <Icon size={20} />

                <span>{item.title}</span>
              </NavLink>
            );
          })}

        </nav>
      </div>

      <div className="sidebar-footer">
        <p>Mews-News</p>
        <span>Новости с разных точек зрения</span>
      </div>

    </aside>
  );
}
