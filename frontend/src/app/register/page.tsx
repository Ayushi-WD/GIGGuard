"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowRight, CheckCircle2, Eye, EyeOff, LoaderCircle, Lock, Mail, ShieldCheck, Sparkles } from "lucide-react";

import { AuthError } from "@/components/auth/auth-error";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/use-auth";

const inputClass =
  "w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 text-sm font-medium text-ink outline-none transition placeholder:text-muted/60 focus:border-forest focus:bg-paper focus:ring-2 focus:ring-forest/15";

export default function RegisterPage() {
  const router = useRouter();
  const { register: supabaseRegister, loading: authLoading } = useAuth();
  const [form, setForm] = useState({
    email: "",
    password: "",
    full_name: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [emailSent, setEmailSent] = useState(false);
  const [emailSentAddress, setEmailSentAddress] = useState("");

  if (emailSent) {
    return (
      <div className="mx-auto max-w-md px-4 py-10 sm:py-16">
        <div className="text-center">
          <div className="mx-auto inline-flex size-16 items-center justify-center rounded-full bg-forest/10 text-forest">
            <CheckCircle2 className="size-8" />
          </div>
          <h1 className="mt-6 font-display text-2xl font-bold text-ink sm:text-3xl">
            Check your email
          </h1>
          <p className="mt-3 text-base leading-relaxed text-muted sm:text-lg">
            We&apos;ve sent a verification email to{" "}
            <span className="font-semibold text-ink">{emailSentAddress}</span>.{" "}
            Please open your inbox and click the confirmation link to activate your account.
          </p>
          <div className="mt-6 rounded-2xl border border-ink/15 bg-cream/40 p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-muted mb-2">
              Next steps
            </p>
            <p className="text-sm text-muted mb-3">
              1. Open the email from GIG-Guard<br />
              2. Click the verification link<br />
              3. Return here and log in
            </p>
          </div>
          <div className="mt-8 flex flex-col gap-3">
            <Button
              type="button"
              onClick={() => router.push("/login")}
              className="w-full justify-center py-3 text-sm shadow-sm"
            >
              Go to login
              <ArrowRight className="size-4" />
            </Button>
            <button
              type="button"
              onClick={() => {
                setEmailSent(false);
                setForm((prev) => ({ ...prev, email: emailSentAddress }));
              }}
              className="w-full rounded-2xl border border-ink/15 bg-paper py-3 text-sm font-semibold text-muted transition hover:bg-cream hover:text-ink"
            >
              Use a different email
            </button>
          </div>
        </div>
      </div>
    );
  }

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
        setEmailSentAddress(emailTrimmed);
        setEmailSent(true);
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

  if (authLoading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <LoaderCircle className="size-8 animate-spin text-forest" />
      </div>
    );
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
              htmlFor="signup-email"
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
            onClick={() => router.push("/login")}
            className="font-semibold text-forest underline hover:text-forest/80 focus:outline-none"
          >
            Log in here
          </button>
        </p>
      </form>
    </>
  );
}
