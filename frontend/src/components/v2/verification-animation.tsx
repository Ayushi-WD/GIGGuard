"use client";

import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Clock, LoaderCircle, RefreshCw } from "lucide-react";

import { TalkToSomeoneButton } from "@/components/talk-to-someone";
import { Button } from "@/components/ui/button";

export interface VerificationStep {
  step: number;
  label: string;
  passed: boolean;
}

export function VerificationAnimation({
  status,
  steps,
  errorMessage,
  onRetry,
  onDone,
}: {
  status: "loading" | "success" | "timeout" | "error";
  steps: VerificationStep[];
  errorMessage?: string | null;
  onRetry: () => void;
  onDone: () => void;
}) {
  const [revealedCount, setRevealedCount] = useState(0);
  const [reducedMotion] = useState(() =>
    typeof window !== "undefined" &&
    Boolean(window.matchMedia?.("(prefers-reduced-motion: reduce)").matches),
  );

  useEffect(() => {
    if (status !== "success") {
      const resetId = setTimeout(() => setRevealedCount(0), 0);
      return () => clearTimeout(resetId);
    }
    if (reducedMotion) {
      const fullId = setTimeout(() => setRevealedCount(steps.length), 0);
      return () => clearTimeout(fullId);
    }
    const t0 = setTimeout(() => setRevealedCount(1), 0);
    const t1 = setTimeout(() => setRevealedCount(2), 750);
    const t2 = setTimeout(() => setRevealedCount(3), 1500);
    const t3 = setTimeout(() => onDone(), 2600);
    return () => {
      clearTimeout(t0);
      clearTimeout(t1);
      clearTimeout(t2);
      clearTimeout(t3);
    };
  }, [status, steps.length, reducedMotion, onDone]);

  const defaultLabels = [
    "Reading your week…",
    "Checking your details…",
    "Working out your fair price…",
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-cream/95 p-4 backdrop-blur-xs">
      <div className="w-full max-w-md rounded-3xl border border-ink/10 bg-paper p-6 shadow-xl sm:p-8">
        {status === "timeout" ? (
          <div className="space-y-4 text-center">
            <Clock className="mx-auto size-12 text-amber-600" />
            <h2 className="font-display text-xl font-bold text-ink">
              This is taking longer than usual
            </h2>
            <p className="text-sm text-muted">
              Your details are saved and we&apos;ll message you.
            </p>
            <div className="flex flex-col gap-2 pt-2">
              <Button type="button" onClick={onRetry} className="w-full justify-center">
                <RefreshCw className="size-4" />
                <span>Try again</span>
              </Button>
              <div className="flex justify-center pt-1">
                <TalkToSomeoneButton screen="verification_timeout" />
              </div>
            </div>
          </div>
        ) : status === "error" ? (
          <div className="space-y-4 text-center">
            <AlertCircle className="mx-auto size-12 text-red-600" />
            <h2 className="font-display text-xl font-bold text-ink">
              Something didn&apos;t go through
            </h2>
            <p className="text-sm text-muted">
              {errorMessage || "We couldn't finish checking your week right now."}
            </p>
            <div className="flex flex-col gap-2 pt-2">
              <Button type="button" onClick={onRetry} className="w-full justify-center">
                <RefreshCw className="size-4" />
                <span>Try again</span>
              </Button>
              <div className="flex justify-center pt-1">
                <TalkToSomeoneButton screen="verification_error" />
              </div>
            </div>
          </div>
        ) : (
          <div className="space-y-5">
            <h2 className="text-center font-display text-xl font-bold text-ink">
              Checking your week
            </h2>
            <div className="space-y-3">
              {defaultLabels.map((fallbackLabel, idx) => {
                const backendItem = steps[idx];
                const label = backendItem?.label || fallbackLabel;
                const isRevealed = status === "success" && idx < revealedCount;
                const isActive = status === "loading" && idx === 0;

                return (
                  <div
                    key={idx}
                    className={`flex items-center gap-3 rounded-2xl border p-4 transition ${
                      isRevealed
                        ? "border-forest/25 bg-forest/5 text-ink"
                        : "border-ink/10 bg-cream/30 text-muted"
                    }`}
                  >
                    {isRevealed ? (
                      backendItem?.passed === false ? (
                        <AlertCircle className="size-5 shrink-0 text-amber-600" />
                      ) : (
                        <CheckCircle2 className="size-5 shrink-0 text-forest" />
                      )
                    ) : isActive || (status === "success" && idx === revealedCount) ? (
                      reducedMotion ? (
                        <Clock className="size-5 shrink-0 text-forest" />
                      ) : (
                        <LoaderCircle className="size-5 shrink-0 animate-spin text-forest" />
                      )
                    ) : (
                      <div className="size-5 shrink-0 rounded-full border-2 border-ink/15" />
                    )}
                    <span className="text-sm font-semibold">{label}</span>
                  </div>
                );
              })}
            </div>
            {status === "success" && reducedMotion && (
              <Button type="button" onClick={onDone} className="w-full justify-center py-3">
                See this week&apos;s price
              </Button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
