import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowRight, Eye, EyeOff, LoaderCircle, Lock, Mail, User } from "lucide-react";

import { AuthError } from "@/components/auth/auth-error";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/use-auth";

export function LoginForm({
  redirectPath,
  onSwitch,
}: {
  redirectPath: string | null;
  onSwitch: () => void;
}) {
  const router = useRouter();
  const { login } = useAuth();
  const [form, setForm] = useState({ emailOrUsername: "", password: "" });
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isEmail, setIsEmail] = useState(true);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    const input = form.emailOrUsername.trim().toLowerCase();
    if (!input) {
      setError("Please enter your email or username.");
      return;
    }
    if (!form.password) {
      setError("Please enter your password.");
      return;
    }

    setLoading(true);
    try {
      const authUser = await login({ username: input, password: form.password });

      if (authUser?.role === "admin") {
        router.push(redirectPath || "/admin");
      } else if (!authUser?.worker_id) {
        router.push("/onboarding");
      } else {
        router.push(redirectPath || "/dashboard");
      }
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Invalid email or password.",
      );
    } finally {
      setLoading(false);
    }
  }

  function handleInputChange(value: string) {
    setForm((prev) => ({ ...prev, emailOrUsername: value }));
    setIsEmail(value.includes("@"));
  }

  return (
    <>
      <AuthError message={error} />

      <form
        onSubmit={handleSubmit}
        className="mt-6 rounded-3xl border border-ink/10 bg-paper p-6 shadow-soft sm:p-8"
      >
        <div className="space-y-4">
          <div>
            <label
              htmlFor="login-email-or-username"
              className="block text-xs font-semibold uppercase tracking-wider text-muted"
            >
              Email or Username
            </label>
            <div className="relative mt-2">
              {isEmail ? (
                <Mail
                  aria-hidden="true"
                  className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted"
                />
              ) : (
                <User
                  aria-hidden="true"
                  className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted"
                />
              )}
              <input
                id="login-email-or-username"
                type="text"
                required
                autoComplete="username"
                value={form.emailOrUsername}
                onChange={(event) => handleInputChange(event.target.value)}
                placeholder={isEmail ? "rider@example.com" : "your username"}
                className="w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 pl-11 pr-4 text-sm font-medium text-ink outline-none transition placeholder:text-muted/60 focus:border-forest focus:bg-paper focus:ring-2 focus:ring-forest/15"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="login-password"
              className="block text-xs font-semibold uppercase tracking-wider text-muted"
            >
              Password
            </label>
            <div className="relative mt-2">
              <Lock
                aria-hidden="true"
                className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted"
              />
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                required
                autoComplete="current-password"
                value={form.password}
                onChange={(event) =>
                  setForm((prev) => ({
                    ...prev,
                    password: event.target.value,
                  }))
                }
                placeholder="••••••••"
                className="w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 pl-11 pr-11 text-sm font-medium text-ink outline-none transition placeholder:text-muted/60 focus:border-forest focus:bg-paper focus:ring-2 focus:ring-forest/15"
              />
              <button
                type="button"
                aria-label={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute right-3.5 top-1/2 -translate-y-1/2 text-muted hover:text-ink"
              >
                {showPassword ? (
                  <EyeOff aria-hidden="true" className="size-4" />
                ) : (
                  <Eye aria-hidden="true" className="size-4" />
                )}
              </button>
            </div>
          </div>
        </div>

        <Button
          type="submit"
          disabled={loading}
          size="lg"
          className="mt-6 w-full"
        >
          {loading ? (
            <>
              <LoaderCircle
                aria-hidden="true"
                className="size-4 animate-spin"
              />
              Signing in...
            </>
          ) : (
            <>
              Log in to account
              <ArrowRight aria-hidden="true" className="size-4" />
            </>
          )}
        </Button>

        <p className="mt-6 text-center text-xs text-muted">
          Don&apos;t have an account yet?{" "}
          <button
            type="button"
            onClick={onSwitch}
            className="font-semibold text-forest underline hover:text-forest-dark"
          >
            Sign up as worker
          </button>
        </p>
      </form>
    </>
  );
}
