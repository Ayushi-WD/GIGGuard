"use client";

import { useCallback, useEffect, useState } from "react";
import { createClient } from "@/lib/supabase";
import { getCurrentUser, loginUser } from "@/lib/api";
import type { AuthUser, LoginCredentials, RegisterPayload } from "@/lib/types";

const LEGACY = "gigguard.legacy_token";
const EVENT = "gigguard-auth-change";

export function useAuth() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const supabase = createClient();

  const syncUser = useCallback(async () => {
    try {
      const { data } = await supabase.auth.getSession();
      if (!data.session && !sessionStorage.getItem(LEGACY)) {
        setUser(null);
      } else {
        setUser(await getCurrentUser());
      }
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, [supabase]);

  useEffect(() => {
    void syncUser();
    // Do not await another Supabase call inside onAuthStateChange.
    const { data } = supabase.auth.onAuthStateChange(() => {
      window.setTimeout(() => { void syncUser(); }, 0);
    });
    const refresh = () => { void syncUser(); };
    window.addEventListener(EVENT, refresh);
    return () => {
      data.subscription.unsubscribe();
      window.removeEventListener(EVENT, refresh);
    };
  }, [supabase, syncUser]);

  const login = useCallback(async (credentials: LoginCredentials): Promise<AuthUser> => {
    sessionStorage.removeItem(LEGACY);
    if (!credentials.username.includes("@")) {
      await supabase.auth.signOut();
      const result = await loginUser(credentials);
      sessionStorage.setItem(LEGACY, result.token);
    } else {
      const { data, error } = await supabase.auth.signInWithPassword({
        email: credentials.username, password: credentials.password,
      });
      if (error || !data.user || !data.session) {
        throw new Error(error?.message ?? "Invalid email or password.");
      }
      if (!data.user.email_confirmed_at) {
        throw new Error("Please verify your email before logging in.");
      }
    }
    const current = await getCurrentUser();
    setUser(current);
    window.dispatchEvent(new Event(EVENT));
    return current;
  }, [supabase]);

  const register = useCallback(async (payload: RegisterPayload): Promise<AuthUser & {emailConfirmationRequired: boolean}> => {
    sessionStorage.removeItem(LEGACY);
    const { data, error } = await supabase.auth.signUp({
      email: payload.email, password: payload.password,
      options: { emailRedirectTo: window.location.origin, data: {full_name: payload.full_name} },
    });
    if (error || !data.user) throw new Error(error?.message ?? "Could not create account.");
    if (!data.session || !data.user.email_confirmed_at) {
      return {id: data.user.id, username: payload.email, email: payload.email, role: "worker", emailConfirmationRequired: true};
    }
    const current = await getCurrentUser();
    setUser(current);
    window.dispatchEvent(new Event(EVENT));
    return {...current, emailConfirmationRequired: false};
  }, [supabase]);

  const logout = useCallback(() => {
    sessionStorage.removeItem(LEGACY);
    setUser(null);
    setLoading(false);
    void supabase.auth.signOut().finally(() => window.dispatchEvent(new Event(EVENT)));
  }, [supabase]);

  return {user, loading, isLoggedIn: Boolean(user), isAdmin: user?.role === "admin", isWorker: user?.role === "worker", login, register, signup: register, logout};
}
