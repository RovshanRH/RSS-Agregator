
import { useState } from "react";

import {
  Link,
  useLocation,
  useNavigate
} from "react-router-dom";

import axios from "axios";

import "./auth.css";

import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();

  const { login } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const registered = (
    location.state as { registered?: boolean } | null
  )?.registered;

  async function handleSubmit(
    event: React.FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setError("");
    setIsLoading(true);

    try {
      await login(email, password);

      const from = (
        location.state as {
          from?: { pathname?: string };
        } | null
      )?.from?.pathname;

      navigate(from || "/feed", {
        replace: true
      });

    } catch (error) {
      if (axios.isAxiosError(error)) {
        if (error.response?.status === 401) {
          setError("Неправильный email или пароль");
        } else {
          setError(
            error.response?.data?.detail ||
            "Не удалось выполнить вход"
          );
        }
      } else {
        setError("Произошла неизвестная ошибка");
      }

    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="auth-page">

      <div className="auth-card">

        <h1>Mews-News</h1>

        <p className="auth-subtitle">
          Войдите, чтобы продолжить чтение новостей
        </p>

        {registered && (
          <p className="auth-success">
            Регистрация прошла успешно! Теперь войдите в аккаунт.
          </p>
        )}

        <form onSubmit={handleSubmit}>

          <label>Email</label>

          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="example@mail.com"
            required
          />

          <label>Пароль</label>

          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Введите пароль"
            required
          />

          {error && (
            <p className="auth-error">{error}</p>
          )}

          <button
            type="submit"
            disabled={isLoading}
          >
            {isLoading ? "Вход..." : "Войти"}
          </button>

        </form>

        <p className="auth-footer">
          Нет аккаунта?{" "}
          <Link to="/register">
            Зарегистрироваться
          </Link>
        </p>

      </div>

    </div>
  );
}
