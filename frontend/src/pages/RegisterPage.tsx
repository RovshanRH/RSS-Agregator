
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import axios from "axios";

import { useAuth } from "../context/AuthContext";

import "./auth.css";

export default function RegisterPage() {
  const navigate = useNavigate();
  const { register } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  async function handleSubmit(
    event: React.FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    setError("");

    if (password.length < 6) {
      setError("Пароль должен содержать минимум 6 символов");
      return;
    }

    if (password !== confirmPassword) {
      setError("Пароли не совпадают");
      return;
    }

    setIsLoading(true);

    try {
      await register({
        email,
        password
      });

      navigate("/login", {
        replace: true,
        state: { registered: true }
      });

    } catch (error) {
      if (axios.isAxiosError(error)) {
        if (error.response?.status === 409) {
          setError("Пользователь с таким email уже существует");
        } else {
          setError(
            error.response?.data?.detail ||
            "Не удалось зарегистрироваться"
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
          Создай аккаунт, чтобы начать читать новости
        </p>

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
            placeholder="Минимум 6 символов"
            minLength={6}
            required
          />

          <label>Повторите пароль</label>

          <input
            type="password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            placeholder="Повторите пароль"
            required
          />

          {error && (
            <p className="auth-error">{error}</p>
          )}

          <button
            type="submit"
            disabled={isLoading}
          >
            {isLoading ? "Регистрация..." : "Зарегистрироваться"}
          </button>

        </form>

        <p className="auth-footer">
          Уже есть аккаунт?{" "}
          <Link to="/login">Войти</Link>
        </p>

      </div>

    </div>
  );
}
