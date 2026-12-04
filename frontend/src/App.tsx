
import {
  Routes,
  Route,
  Navigate
} from "react-router-dom";

import MainLayout from "./components/layout/MainLayout";

import ProtectedRoute from "./components/auth/ProtectedRoute";

import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import FeedPage from "./pages/FeedPage";
import FavoritesPage from "./pages/FavoritesPage";

function PlaceholderPage({
  title
}: {
  title: string
}) {
  return (
    <div>
      <h2>{title}</h2>
      <p>Раздел находится в разработке.</p>
    </div>
  );
}

function App() {
  return (
    <Routes>

      {/* Публичные страницы */}

      <Route
        path="/login"
        element={<LoginPage />}
      />

      <Route
        path="/register"
        element={<RegisterPage />}
      />


      {/* Защищённые страницы */}

      <Route element={<ProtectedRoute />}>

        <Route element={<MainLayout />}>

          <Route
            path="/feed"
            element={<FeedPage />}
          />

          <Route
            path="/feed"
            element={
              <PlaceholderPage title="Новостная лента" />
            }
          />

          <Route
            path="/favorites"
            element={<FavoritesPage />}
          />

          <Route
            path="/topics"
            element={
              <PlaceholderPage title="Мои темы" />
            }
          />

          <Route
            path="/sources"
            element={
              <PlaceholderPage title="Источники" />
            }
          />

          <Route
            path="/compare"
            element={
              <PlaceholderPage title="Сравнение новостей" />
            }
          />

          <Route
            path="/profile"
            element={
              <PlaceholderPage title="Мой профиль" />
            }
          />

        </Route>

      </Route>

      {/* Несуществующие страницы */}

      <Route
        path="*"
        element={<Navigate to="/" replace />}
      />

    </Routes>
  );
}

export default App;
