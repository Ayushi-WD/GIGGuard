"use client";

import { useState } from "react";
import { CheckCircle2, HelpCircle, LoaderCircle, ShieldCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useLang } from "@/lib/i18n";
import type { V2PriceBreakdown } from "@/lib/types";

export function PriceBreakdownCard({
  weeklyPremium,
  breakdown,
  onStartCover,
  startingCover,
  coverStarted,
}: {
  weeklyPremium: string | number;
  breakdown?: V2PriceBreakdown | null;
  onStartCover?: () => void;
  startingCover?: boolean;
  coverStarted?: boolean;
}) {
  const { t } = useLang();
  const [showGlossary, setShowGlossary] = useState(false);

  const fmt = (val: string | number | undefined) => {
    const num = Number(val ?? 0);
    const sign = num < 0 ? "−" : "";
    return `${sign}₹${Math.abs(num).toFixed(0)}`;
  };

  return (
    <div className="rounded-3xl border border-ink/10 bg-paper p-6 shadow-soft sm:p-8">
      <p className="text-xs font-semibold uppercase tracking-wider text-forest">
        {t("price.heading")}
      </p>
      <div className="mt-2 flex items-baseline gap-2">
        <span className="font-display text-4xl font-bold text-ink">
          ₹{Number(weeklyPremium).toFixed(0)}
        </span>
        <span className="text-sm text-muted">/ week</span>
      </div>
      <p className="mt-1 text-sm text-muted">{t("price.sub")}</p>

      {breakdown && (
        <div className="mt-5 space-y-2.5 rounded-2xl bg-cream/50 p-4 text-sm">
          <div className="flex items-center justify-between">
            <span className="text-muted">City & weather risk</span>
            <span className="font-semibold text-ink">{fmt(breakdown.risk_part)}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted">
              Checked daily earnings (₹{Number(breakdown.checked_income).toFixed(0)}/day)
            </span>
            <span className="font-semibold text-ink">+{fmt(breakdown.earnings_part)}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted">
              Working hours ({Number(breakdown.hours_per_day).toFixed(1)} hrs/day)
            </span>
            <span className="font-semibold text-ink">
              {Number(breakdown.hours_part) >= 0 ? "+" : ""}
              {fmt(breakdown.hours_part)}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted">
              Steady-week discount ({breakdown.clean_weeks_streak} clean weeks)
            </span>
            <span className="font-semibold text-forest">
              {fmt(breakdown.steady_week_discount)}
            </span>
          </div>
          <div className="border-t border-ink/10 pt-2.5 flex items-center justify-between font-bold text-ink">
            <span>Weekly price (capped ₹35–₹110)</span>
            <span>₹{Number(breakdown.total).toFixed(0)}</span>
          </div>
        </div>
      )}

      <button
        type="button"
        onClick={() => setShowGlossary((s) => !s)}
        className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-forest hover:underline"
      >
        <HelpCircle className="size-3.5" />
        <span>{showGlossary ? "Hide plain-word guide" : "What do these parts mean?"}</span>
      </button>

      {showGlossary && (
        <div className="mt-3 space-y-1.5 rounded-2xl border border-ink/10 bg-cream/30 p-3.5 text-xs text-muted">
          <p><strong className="text-ink">City & weather risk:</strong> How often rain, heat, or poor air hits your city.</p>
          <p><strong className="text-ink">Checked earnings:</strong> More income protected means a slightly higher price.</p>
          <p><strong className="text-ink">Working hours:</strong> More hours outdoors means more time exposed to weather.</p>
          <p><strong className="text-ink">Steady-week discount:</strong> ₹2 off for every 4 clean weekly check-ins in a row.</p>
        </div>
      )}

      {onStartCover && (
        <div className="mt-6">
          {coverStarted ? (
            <div className="flex items-center justify-center gap-2 rounded-2xl border border-forest/25 bg-forest/5 py-3.5 text-sm font-semibold text-forest">
              <CheckCircle2 className="size-5" />
              <span>Your cover for this week is active</span>
            </div>
          ) : (
            <Button
              type="button"
              onClick={onStartCover}
              disabled={startingCover}
              className="w-full justify-center py-3.5 text-base"
            >
              {startingCover ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <ShieldCheck className="size-5" />
              )}
              <span>Pay ₹{Number(weeklyPremium).toFixed(0)} & start this week&apos;s cover</span>
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
