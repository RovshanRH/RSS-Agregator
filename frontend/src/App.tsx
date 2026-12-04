import { Routes, Route, Navigate } from "react-router-dom";

import FeedPage from "./pages/FeedPage";
import LoginPage from "./pages/LoginPage";

function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />

      <Route
        path="/feed"
        element={
          sessionStorage.getItem("access_token")
            ? <FeedPage />
            : <Navigate to="/login" replace />
        }
      />

      <Route
        path="/"
        element={<Navigate to="/feed" replace />}
      />
    </Routes>
  );
}

export default App;