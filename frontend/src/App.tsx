
import {
  Routes,
  Route,
  Navigate
} from "react-router-dom";

import MainLayout from "./components/layout/MainLayout";
import ProtectedRoute from "./components/auth/ProtectedRoute";

function PlaceholderPage({ title }: { title: string }) {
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


      <Route
        path="/login"
        element={
          <PlaceholderPage title="Вход в аккаунт" />
        }
      />

      <Route
        path="/register"
        element={
          <PlaceholderPage title="Регистрация" />
        }
      />


      <Route element={<ProtectedRoute />}>

        <Route element={<MainLayout />}>

          <Route
            path="/"
            element={<Navigate to="/feed" replace />}
          />

          <Route
            path="/feed"
            element={<PlaceholderPage title="Новостная лента" />}
          />

          <Route
            path="/favorites"
            element={<PlaceholderPage title="Избранное" />}
          />

          <Route
            path="/topics"
            element={<PlaceholderPage title="Мои темы" />}
          />

          <Route
            path="/sources"
            element={<PlaceholderPage title="Источники" />}
          />

          <Route
            path="/compare"
            element={<PlaceholderPage title="Сравнение новостей" />}
          />

          <Route
            path="/profile"
            element={<PlaceholderPage title="Мой профиль" />}
          />

        </Route>

      </Route>


      <Route
        path="*"
        element={<Navigate to="/feed" replace />}
      />

    </Routes>
  );
}

export default App;
