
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
import TopicsPage from "./pages/TopicsPage";
import SourcesPage from "./pages/SourcesPage";
import ProfilePage from "./pages/ProfilePage";
import ComparePage from "./pages/ComparePage";
import ComparisonCandidatesPage from "./pages/ComparisonCandidatesPage";
import AdminRoute from "./components/auth/AdminRoute";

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
            path="/favorites"
            element={<FavoritesPage />}
          />

          <Route
            path="/topics"
            element={<TopicsPage />}
          />

          <Route path="/sources" element={<SourcesPage />} />

          <Route element={<AdminRoute />}>
            <Route
              path="/compare/candidates"
              element={<ComparisonCandidatesPage />}
            />
          </Route>

          <Route
            path="/compare"
            element={<ComparePage />}
          />

          <Route
            path="/compare/:eventId"
            element={<ComparePage />}
          />

          <Route
            path="/profile"
            element={<ProfilePage />}
          />

        </Route>

      </Route>

      {/* Несуществующие страницы */}

      <Route
        path="*"
        element={<Navigate to="/feed" replace />}
      />

    </Routes>
  );
}

export default App;
