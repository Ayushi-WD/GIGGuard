"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowRight, Eye, EyeOff, LoaderCircle, Lock, Mail, ShieldCheck, Sparkles } from "lucide-react";

import { AuthError } from "@/components/auth/auth-error";
import { TalkToSomeoneButton } from "@/components/talk-to-someone";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/use-auth";

const inputClass =
  "w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 text-sm font-medium text-ink outline-none transition placeholder:text-muted/60 focus:border-forest focus:bg-paper focus:ring-2 focus:ring-forest/15";

export function SignupForm({
  onSwitch,
}: {
  redirectPath?: string | null;
  onSwitch: () => void;
}) {
  const router = useRouter();
  const { register: supabaseRegister, loading: authLoading } = useAuth();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    const emailTrimmed = form.email.trim().toLowerCase();
    if (!emailTrimmed || !emailTrimmed.includes("@") || !emailTrimmed.includes(".")) {
      setError("Please enter a valid email address.");
      return;
    }
    if (form.password.length < 8) {
      setError("Please use at least 8 characters for your password.");
      return;
    }
    if (!form.full_name.trim()) {
      setError("Please enter your full name.");
      return;
    }

    setLoading(true);
    try {
      const authUser = await supabaseRegister({
        email: emailTrimmed,
        password: form.password,
        full_name: form.full_name.trim(),
      });

      if (authUser.emailConfirmationRequired) {
        setError(
          "Account created. Please check your email and verify your address before continuing.",
        );
        setLoading(false);
        return;
      }

      router.push("/welcome");
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Could not create your account. Want to try again?",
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
            <span>Let&apos;s get you set up. It takes about 2 minutes.</span>
          </div>
          <p className="mt-1 text-muted">
            Create your account with email and password. We&apos;ll send a verification
            email to confirm your address before you can continue.
          </p>
        </div>

        <div className="space-y-4">
          <div>
            <label
              htmlFor="signup-name"
              className="block text-xs font-semibold uppercase tracking-wider text-muted"
            >
              Full Name
            </label>
            <div className="relative mt-2">
              <input
                id="signup-name"
                type="text"
                required
                autoComplete="name"
                value={form.full_name}
                onChange={(e) =>
                  setForm((prev) => ({ ...prev, full_name: e.target.value }))
                }
                placeholder="Rajesh Kumar"
                className={`${inputClass} pl-4 pr-4`}
              />
            </div>
          </div>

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
                onChange={(e) =>
                  setForm((prev) => ({ ...prev, email: e.target.value }))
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
              Password (at least 8 characters)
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
                minLength={8}
                autoComplete="new-password"
                value={form.password}
                onChange={(e) =>
                  setForm((prev) => ({
                    ...prev,
                    password: e.target.value,
                  }))
                }
                placeholder="At least 8 characters"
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
        </div>

        <div className="mt-4 flex items-center justify-between gap-2 text-xs text-muted">
          <div className="flex items-center gap-2">
            <ShieldCheck className="size-3.5 text-forest" />
            <span>Your details stay private.</span>
          </div>
          <TalkToSomeoneButton screen="signup" />
        </div>

        <Button
          type="submit"
          disabled={loading || authLoading}
          className="mt-6 w-full justify-center py-3 text-sm shadow-sm"
        >
          {loading || authLoading ? (
            <>
              <LoaderCircle className="size-4 animate-spin" />
              <span>Creating your account...</span>
            </>
          ) : (
            <>
              <span>Create Account</span>
              <ArrowRight className="size-4" />
            </>
          )}
        </Button>

        <p className="mt-4 text-center text-xs text-muted">
          Already have an account?{" "}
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
