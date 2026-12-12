import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, type ReactNode } from "react";
import { apiRequest } from "../api/client";

export type User = {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  is_verified: boolean;
  roles: string[];
  created_at: string;
};

type AuthContextValue = {
  user: User | null;
  loading: boolean;
  login: (data: { email: string; password: string; remember_me?: boolean }) => Promise<User>;
  register: (data: {
    full_name: string;
    email: string;
    phone: string;
    password: string;
    confirm_password: string;
  }) => Promise<User>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const session = useQuery({
    queryKey: ["session"],
    queryFn: async () => {
      const res = await apiRequest<{ authenticated: boolean; user: User | null }>(
        "/auth/session",
        {},
        false,
      );
      if (!res.authenticated && document.cookie.includes("vael_csrf=")) {
        try {
          return await apiRequest<User>("/auth/refresh", { method: "POST" }, false);
        } catch {
          return null;
        }
      }
      return res.user;
    },
    retry: false,
    staleTime: 60_000,
  });

  const saveUser = (user: User) => {
    client.setQueryData(["session"], user);
    return user;
  };

  useEffect(() => {
    const onExpired = () => {
      client.setQueryData(["session"], null);
    };
    window.addEventListener("vael:session-expired", onExpired);
    return () => window.removeEventListener("vael:session-expired", onExpired);
  }, [client]);

  return (
    <AuthContext.Provider
      value={{
        user: session.data || null,
        loading: session.isPending,
        login: async (data) =>
          saveUser(
            await apiRequest<User>("/auth/login", { method: "POST", body: JSON.stringify(data) }),
          ),
        register: async (data) =>
          saveUser(
            await apiRequest<User>("/auth/register", {
              method: "POST",
              body: JSON.stringify(data),
            }),
          ),
        logout: async () => {
          try {
            await apiRequest("/auth/logout", { method: "POST" }, false);
          } finally {
            client.setQueryData(["session"], null);
            client.removeQueries({ queryKey: ["addresses"] });
            client.removeQueries({ queryKey: ["orders"] });
            client.removeQueries({ queryKey: ["admin-notifications"] });
          }
        },
        refreshUser: async () => {
          await session.refetch();
        },
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
