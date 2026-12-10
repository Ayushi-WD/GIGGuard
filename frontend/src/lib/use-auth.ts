"use client";

import { useCallback, useEffect, useState } from "react";

import { createClient } from "@/lib/supabase";
import type { AuthUser, LoginCredentials, RegisterPayload, UserRole } from "@/lib/types";

export function useAuth() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const supabase = createClient();

  const mapSupabaseUser = useCallback((supabaseUser: {
    id: string;
    email?: string | null | undefined;
    user_metadata?: Record<string, unknown> | null | undefined;
    access_token: string | null;
    email_confirmed_at: string | null;
  }): AuthUser => {
    const meta = supabaseUser.user_metadata ?? {};
    const role = (meta.role as UserRole) ?? "worker";
    return {
      id: supabaseUser.id,
      username: supabaseUser.email ?? supabaseUser.id,
      role,
      worker_id: (meta.worker_id as string | null) ?? undefined,
      full_name: (meta.full_name as string | null) ?? undefined,
      email: supabaseUser.email ?? null,
      token: supabaseUser.access_token ?? undefined,
      worker: null,
    };
  }, []);

  const syncUser = useCallback(async () => {
    try {
      const { data } = await supabase.auth.getUser();
      const supabaseUser = data?.user;
      if (supabaseUser) {
        setUser(mapSupabaseUser(supabaseUser as any));
      } else {
        setUser(null);
      }
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, [supabase, mapSupabaseUser]);

  useEffect(() => {
    syncUser();

    const { data: authListener } = supabase.auth.onAuthStateChange((event, session) => {
      if (event === "SIGNED_IN" || event === "TOKEN_REFRESHED" || event === "USER_UPDATED") {
        if (session?.user) {
          setUser(mapSupabaseUser(session.user as any));
        }
      } else if (event === "SIGNED_OUT") {
        setUser(null);
        setLoading(false);
      }
    });

    return () => {
      authListener.subscription.unsubscribe();
    };
  }, [supabase, mapSupabaseUser, syncUser]);

  const login = useCallback(
    async (credentials: LoginCredentials): Promise<AuthUser> => {
      const { data, error } = await supabase.auth.signInWithPassword({
        email: credentials.username,
        password: credentials.password,
      });

      if (error || !data.user) {
        throw new Error(error?.message ?? "Invalid email or password.");
      }

      if (!data.user.email_confirmed_at) {
        throw new Error(
          "Please verify your email before logging in. Check your inbox for a confirmation link.",
        );
      }

      setUser(mapSupabaseUser(data.user as any));
      return mapSupabaseUser(data.user as any);
    },
    [supabase, mapSupabaseUser],
  );

  const register = useCallback(
    async (payload: RegisterPayload): Promise<AuthUser & { emailConfirmationRequired: boolean }> => {
      const { data, error } = await supabase.auth.signUp({
        email: payload.email,
        password: payload.password,
        options: {
          data: {
            full_name: payload.full_name,
            role: "worker",
          },
        },
      });

      if (error || !data.user) {
        throw new Error(error?.message ?? "Could not create account.");
      }

      const emailConfirmationRequired = !data.user.email_confirmed_at;

      setUser(mapSupabaseUser(data.user as any));
      return {
        ...mapSupabaseUser(data.user as any),
        emailConfirmationRequired,
      };
    },
    [supabase, mapSupabaseUser],
  );

  const logout = useCallback(() => {
    supabase.auth.signOut();
    setUser(null);
    setLoading(false);
  }, [supabase]);

  return {
    user,
    loading,
    isLoggedIn: Boolean(user),
    isAdmin: user?.role === "admin",
    isWorker: user?.role === "worker",
    login,
    register,
    signup: register,
    logout,
  };
}
