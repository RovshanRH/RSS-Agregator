
import { NavLink, useLocation } from "react-router-dom";

import type { LucideIcon } from "lucide-react";

import {
  House,
  Newspaper,
  Bookmark,
  Tags,
  Rss,
  Scale,
  UserRound,
  ClipboardCheck,
} from "lucide-react";

import { useAuth } from "../../context/useAuth";

import "./layout.css";

interface MenuItem {
  title: string;
  path: string;
  icon: LucideIcon;
  adminOnly?: boolean;
}

const menuItems: MenuItem[] = [
  {
    title: "Главная",
    path: "/feed",
    icon: House,
  },
  {
    title: "Новостная лента",
    path: "/feed",
    icon: Newspaper,
  },
  {
    title: "Избранное",
    path: "/favorites",
    icon: Bookmark,
  },
  {
    title: "Мои темы",
    path: "/topics",
    icon: Tags,
  },
  {
    title: "Источники",
    path: "/sources",
    icon: Rss,
  },
  {
    title: "Сравнение новостей",
    path: "/compare",
    icon: Scale,
  },
  {
    title: "Модерация совпадений",
    path: "/compare/candidates",
    icon: ClipboardCheck,
    adminOnly: true,
  },
  {
    title: "Профиль",
    path: "/profile",
    icon: UserRound,
  },
];

export default function Sidebar() {
  const location = useLocation();
  const { user } = useAuth();

  const visibleMenuItems = menuItems.filter(
    (item) =>
      !item.adminOnly || user?.role === "admin",
  );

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

          {visibleMenuItems.map((item, index) => {
            const Icon = item.icon;

            const isCompareActive =
              item.path === "/compare" &&
              (
                location.pathname === "/compare" ||
                (
                  location.pathname.startsWith("/compare/") &&
                  location.pathname !== "/compare/candidates"
                )
              );

            return (
              <NavLink
                key={`${item.title}-${index}`}
                to={item.path}
                end={
                  item.path === "/feed" ||
                  item.path === "/compare/candidates"
                }
                className={({ isActive }) => {
                  const active =
                    item.path === "/compare"
                      ? isCompareActive
                      : isActive;

                  return `sidebar-link ${
                    active ? "active" : ""
                  }`;
                }}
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
