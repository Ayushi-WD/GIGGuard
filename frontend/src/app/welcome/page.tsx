"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  ArrowRight,
  CloudRain,
  HandCoins,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import { TalkToSomeoneButton } from "@/components/talk-to-someone";
import { Button } from "@/components/ui/button";
import { LanguageToggle, useLang } from "@/lib/i18n";

export default function WelcomeTourPage() {
  const router = useRouter();
  const { t } = useLang();
  const [step, setStep] = useState(0);

  const screens = [
    {
      icon: CloudRain,
      title: t("welcome.step1.title"),
      body: t("welcome.step1.body"),
    },
    {
      icon: Sparkles,
      title: t("welcome.step2.title"),
      body: t("welcome.step2.body"),
    },
    {
      icon: HandCoins,
      title: t("welcome.step3.title"),
      body: t("welcome.step3.body"),
      showExample: true,
    },
  ];

  const current = screens[step];
  const Icon = current.icon;

  return (
    <div className="mx-auto max-w-xl px-4 py-10 sm:py-16">
      <div className="mb-6 flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wider text-muted">
          {step + 1} / {screens.length}
        </span>
        <div className="flex items-center gap-2">
          <LanguageToggle />
          {step < screens.length - 1 && (
            <button
              type="button"
              onClick={() => setStep(screens.length - 1)}
              className="text-xs font-semibold text-muted underline hover:text-ink"
            >
              Skip
            </button>
          )}
        </div>
      </div>

      <div className="rounded-3xl border border-ink/10 bg-paper p-6 shadow-soft sm:p-8">
        <div className="inline-flex size-14 items-center justify-center rounded-2xl bg-forest/10 text-forest">
          <Icon className="size-7" />
        </div>

        <h1 className="mt-5 font-display text-2xl font-bold text-ink sm:text-3xl">
          {current.title}
        </h1>
        <p className="mt-3 text-base leading-relaxed text-muted">
          {current.body}
        </p>

        {current.showExample && (
          <div className="mt-6 rounded-2xl border border-forest/20 bg-forest/5 p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-forest">
              {t("welcome.example.title")}
            </p>
            <p className="mt-1.5 text-sm leading-relaxed text-ink">
              {t("welcome.example.body")}
            </p>
          </div>
        )}

        <div className="mt-6 flex items-center gap-2">
          {screens.map((_, idx) => (
            <div
              key={idx}
              className={`h-2 flex-1 rounded-full transition ${
                idx <= step ? "bg-forest" : "bg-ink/10"
              }`}
            />
          ))}
        </div>

        <div className="mt-8 flex flex-col gap-3">
          {step < screens.length - 1 ? (
            <Button
              type="button"
              onClick={() => setStep((s) => s + 1)}
              className="w-full justify-center py-3.5 text-base"
            >
              <span>Next</span>
              <ArrowRight className="size-4" />
            </Button>
          ) : (
            <>
              <Button
                type="button"
                onClick={() => router.push("/onboarding")}
                className="w-full justify-center py-3.5 text-base shadow-sm"
              >
                <ShieldCheck className="size-5" />
                <span>{t("welcome.cta")}</span>
              </Button>
              <button
                type="button"
                onClick={() => router.push("/")}
                className="w-full rounded-2xl border border-ink/15 bg-paper py-3 text-sm font-semibold text-muted transition hover:bg-cream hover:text-ink"
              >
                {t("welcome.later")}
              </button>
            </>
          )}
        </div>

        <div className="mt-6 flex justify-center">
          <TalkToSomeoneButton screen="welcome" />
        </div>
      </div>
    </div>
  );
}
