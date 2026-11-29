"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  ArrowRight,
  Eye,
  EyeOff,
  LoaderCircle,
  Lock,
  Mail,
  Shield,
  Sparkles,
} from "lucide-react";

import { AuthError } from "@/components/auth/auth-error";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/use-auth";

const inputClass =
  "w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 text-sm font-medium text-ink outline-none transition placeholder:text-muted/60 focus:border-forest focus:bg-paper focus:ring-2 focus:ring-forest/15";

export function SignupForm({
  redirectPath,
  onSwitch,
}: {
  redirectPath: string | null;
  onSwitch: () => void;
}) {
  const router = useRouter();
  const { register } = useAuth();
  const [form, setForm] = useState({
    email: "",
    password: "",
    confirmPassword: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    const emailTrimmed = form.email.trim();
    if (!emailTrimmed) {
      setError("Please enter your email address.");
      return;
    }
    if (!emailTrimmed.includes("@") || !emailTrimmed.includes(".")) {
      setError("Please enter a valid email address.");
      return;
    }
    if (form.password.length < 6) {
      setError("Password must be at least 6 characters long.");
      return;
    }
    if (form.password !== form.confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setLoading(true);
    try {
      await register({
        email: emailTrimmed,
        password: form.password,
        confirm_password: form.confirmPassword,
      });

      // Immediate redirect to guided onboarding
      router.push("/onboarding");
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : caught instanceof Error
            ? caught.message
            : "Could not create account. Please try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <AuthError message={error} />

      <form
        onSubmit={handleSubmit}
        className="mt-6 rounded-3xl border border-ink/10 bg-paper p-6 shadow-soft sm:p-8"
      >
        <div className="mb-6 rounded-2xl border border-forest/15 bg-forest/5 p-4 text-xs text-forest">
          <div className="flex items-center gap-2 font-semibold">
            <Sparkles className="size-4" />
            <span>Fast, Low-Friction Signup</span>
          </div>
          <p className="mt-1 text-muted">
            Create your account with just email and password. You will complete your gig delivery profile, identity verification, and nominee setup in the next step.
          </p>
        </div>

        <div className="space-y-4">
          <div>
            <label
              htmlFor="signup-email"
              className="block text-xs font-semibold uppercase tracking-wider text-muted"
            >
              Email Address
            </label>
            <div className="relative mt-2">
              <Mail
                aria-hidden="true"
                className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted"
              />
              <input
                id="signup-email"
                type="email"
                required
                autoComplete="email"
                value={form.email}
                onChange={(event) =>
                  setForm((prev) => ({ ...prev, email: event.target.value }))
                }
                placeholder="rider@example.com"
                className={`${inputClass} pl-11 pr-4`}
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="signup-password"
              className="block text-xs font-semibold uppercase tracking-wider text-muted"
            >
              Set Password
            </label>
            <div className="relative mt-2">
              <Lock
                aria-hidden="true"
                className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted"
              />
              <input
                id="signup-password"
                type={showPassword ? "text" : "password"}
                required
                minLength={6}
                autoComplete="new-password"
                value={form.password}
                onChange={(event) =>
                  setForm((prev) => ({
                    ...prev,
                    password: event.target.value,
                  }))
                }
                placeholder="At least 6 characters"
                className={`${inputClass} pl-11 pr-11`}
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-muted hover:text-ink focus:outline-none"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? (
                  <EyeOff className="size-4" />
                ) : (
                  <Eye className="size-4" />
                )}
              </button>
            </div>
          </div>

          <div>
            <label
              htmlFor="signup-confirm-password"
              className="block text-xs font-semibold uppercase tracking-wider text-muted"
            >
              Confirm Password
            </label>
            <div className="relative mt-2">
              <Lock
                aria-hidden="true"
                className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted"
              />
              <input
                id="signup-confirm-password"
                type={showPassword ? "text" : "password"}
                required
                minLength={6}
                autoComplete="new-password"
                value={form.confirmPassword}
                onChange={(event) =>
                  setForm((prev) => ({
                    ...prev,
                    confirmPassword: event.target.value,
                  }))
                }
                placeholder="Re-enter your password"
                className={`${inputClass} pl-11 pr-4`}
              />
            </div>
          </div>
        </div>

        <div className="mt-4 flex items-center gap-2 text-xs text-muted">
          <Shield className="size-3.5 text-forest" />
          <span>Your data is protected under IRDAI micro-insurance privacy protocols.</span>
        </div>

        <Button
          type="submit"
          disabled={loading}
          className="mt-6 w-full justify-center py-3 text-sm shadow-sm"
        >
          {loading ? (
            <>
              <LoaderCircle className="size-4 animate-spin" />
              <span>Creating your account...</span>
            </>
          ) : (
            <>
              <span>Create Account & Continue</span>
              <ArrowRight className="size-4" />
            </>
          )}
        </Button>

        <p className="mt-4 text-center text-xs text-muted">
          Already registered?{" "}
          <button
            type="button"
            onClick={onSwitch}
            className="font-semibold text-forest underline hover:text-forest/80 focus:outline-none"
          >
            Log in here
          </button>
        </p>
      </form>
    </>
  );
}
