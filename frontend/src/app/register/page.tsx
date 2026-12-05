"use client";

import { useRouter } from "next/navigation";
import { ShieldCheck } from "lucide-react";

import { SignupForm } from "@/components/auth/signup-form";
import { LanguageToggle } from "@/lib/i18n";

export default function RegisterPage() {
  const router = useRouter();

  return (
    <div className="mx-auto max-w-md px-4 py-10 sm:py-16">
      <div className="flex items-center justify-between">
        <div className="inline-flex items-center gap-2 rounded-full border border-forest/20 bg-forest/5 px-3 py-1 text-xs font-semibold text-forest">
          <ShieldCheck className="size-3.5" />
          <span>GIG-Guard Account</span>
        </div>
        <LanguageToggle />
      </div>

      <h1 className="mt-4 font-display text-2xl font-bold text-ink sm:text-3xl">
        Create your account
      </h1>
      <p className="mt-1 text-sm text-muted">
        Enter your email and a password to get started.
      </p>

      <SignupForm onSwitch={() => router.push("/login")} />
    </div>
  );
}
