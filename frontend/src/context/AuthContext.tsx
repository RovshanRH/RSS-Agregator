
import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode
} from "react";

import {
  register as registerRequest,
  login as loginRequest,
  getMe,
  logoutRequest,
  logoutLocal
} from "../api/auth";

import type {
  User,
  RegisterData
} from "../types/auth";

interface AuthContextType {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;

  login: (email: string, password: string) => Promise<void>;

  register: (data: RegisterData) => Promise<void>;

  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | null>(null);

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;

    async function initializeAuth() {
      const accessToken =
        sessionStorage.getItem("access_token");

      const refreshToken =
        sessionStorage.getItem("refresh_token");

      if (!accessToken && !refreshToken) {
        setIsLoading(false);
        return;
      }

      try {
        const currentUser = await getMe();

        if (isMounted) {
          setUser(currentUser);
        }
      } catch (error) {
        console.error("Не удалось восстановить сессию:", error);

        logoutLocal();

        if (isMounted) {
          setUser(null);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    initializeAuth();

    return () => {
      isMounted = false;
    };
  }, []);

  async function handleLogin(
    email: string,
    password: string
  ) {
    await loginRequest(email, password);

    try {
      const currentUser = await getMe();
      setUser(currentUser);
    } catch (error) {
      logoutLocal();
      throw error;
    }
  }

  async function handleRegister(data: RegisterData) {
    await registerRequest(data);
  }

  async function handleLogout() {
    try {
      await getMe();

      const refreshToken =
        sessionStorage.getItem("refresh_token");

      if (refreshToken) {
        await logoutRequest(refreshToken);
      }
    } catch (error) {
      console.error("Не удалось выполнить выход на сервере:", error);
    } finally {
      logoutLocal();
      setUser(null);
    }
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated: user !== null,
        login: handleLogin,
        register: handleRegister,
        logout: handleLogout
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

// Удобный хук для доступа к авторизации
export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error(
      "useAuth должен использоваться внутри AuthProvider"
    );
  }

  return context;
}
