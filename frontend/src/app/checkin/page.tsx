"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  LoaderCircle,
  Upload,
} from "lucide-react";

import { TalkToSomeoneButton } from "@/components/talk-to-someone";
import { Button } from "@/components/ui/button";
import { PriceBreakdownCard } from "@/components/v2/price-breakdown";
import {
  VerificationAnimation,
  type VerificationStep,
} from "@/components/v2/verification-animation";
import {
  activatePolicy,
  getDefaultCheckinWeek,
  getWorkerCheckins,
  submitWeeklyCheckin,
} from "@/lib/api";
import { LanguageToggle, useLang } from "@/lib/i18n";
import { getAuthUser } from "@/lib/storage";
import type { CheckinSubmitResponse } from "@/lib/types";

const inputClass =
  "w-full rounded-2xl border border-ink/15 bg-cream/40 px-4 py-3.5 text-lg font-semibold text-ink outline-none transition focus:border-forest focus:bg-paper focus:ring-2 focus:ring-forest/15";

function readFileAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("Could not read file"));
    reader.readAsDataURL(file);
  });
}

export default function WeeklyCheckinPage() {
  const router = useRouter();
  const { t } = useLang();

  const [workerId, setWorkerId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [weekStart, setWeekStart] = useState("");
  const [weekEnd, setWeekEnd] = useState("");
  const [daysWorked, setDaysWorked] = useState("6");
  const [lowestDay, setLowestDay] = useState("400");
  const [highestDay, setHighestDay] = useState("700");
  const [totalEarned, setTotalEarned] = useState("3300");
  const [avgHours, setAvgHours] = useState("8");
  const [screenshotDataUrl, setScreenshotDataUrl] = useState<string | undefined>(undefined);
  const [screenshotName, setScreenshotName] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  // Verification animation state
  const [animState, setAnimState] = useState<
    "idle" | "loading" | "success" | "timeout" | "error"
  >("idle");
  const [animSteps, setAnimSteps] = useState<VerificationStep[]>([]);
  const [animError, setAnimError] = useState<string | null>(null);
  const [submitResult, setSubmitResult] = useState<CheckinSubmitResponse | null>(null);
  const [showPrice, setShowPrice] = useState(false);

  // Policy activation
  const [startingCover, setStartingCover] = useState(false);
  const [coverStarted, setCoverStarted] = useState(false);
  const [coverError, setCoverError] = useState<string | null>(null);

  useEffect(() => {
    const auth = getAuthUser();
    if (!auth?.token) {
      router.replace("/login");
      return;
    }
    if (!auth.worker_id) {
      router.replace("/onboarding");
      return;
    }
    const wid = auth.worker_id;
    Promise.all([
      getDefaultCheckinWeek().catch(() => null),
      getWorkerCheckins(wid).catch(() => []),
    ])
      .then(([week, past]) => {
        setWorkerId(wid);
        if (week) {
          setWeekStart(week.week_start);
          setWeekEnd(week.week_end);
        }
        if (past && past.length > 0) {
          const last = past[0];
          setDaysWorked(String(last.days_worked));
          setLowestDay(String(Number(last.lowest_day_earnings)));
          setHighestDay(String(Number(last.highest_day_earnings)));
          setTotalEarned(String(Number(last.total_earned)));
          setAvgHours(String(last.average_hours_per_day));
        }
      })
      .finally(() => setLoading(false));
  }, [router]);

  const handleAnimDone = useCallback(() => {
    setAnimState("idle");
    setShowPrice(true);
  }, []);

  async function handleSubmit(e?: React.FormEvent) {
    e?.preventDefault();
    if (!workerId) return;
    setFormError(null);
    setCoverError(null);

    const days = Number(daysWorked);
    const low = Number(lowestDay);
    const high = Number(highestDay);
    const total = Number(totalEarned);
    const hrs = Number(avgHours);

    if (days > 0 && low > high) {
      setFormError("That number doesn't look right. Lowest day cannot be above highest day.");
      return;
    }
    if (high > 5000) {
      setFormError("Highest day's earnings cannot be above ₹5,000.");
      return;
    }

    setAnimState("loading");
    setAnimError(null);

    const timeoutId = setTimeout(() => {
      setAnimState((prev) => (prev === "loading" ? "timeout" : prev));
    }, 15000);

    try {
      const res = await submitWeeklyCheckin({
        worker_id: workerId,
        week_start: weekStart || undefined,
        days_worked: days,
        lowest_day_earnings: days === 0 ? 0 : low,
        highest_day_earnings: days === 0 ? 0 : high,
        total_earned: days === 0 ? 0 : total,
        average_hours_per_day: Math.min(16, Math.max(1, hrs || 6)),
        earnings_screenshot_data_url: screenshotDataUrl,
      });
      clearTimeout(timeoutId);
      setSubmitResult(res);
      setAnimSteps(res.checks);
      setAnimState("success");
    } catch (err) {
      clearTimeout(timeoutId);
      setAnimError(err instanceof Error ? err.message : "Could not submit your week.");
      setAnimState("error");
    }
  }

  async function handleStartCover() {
    if (!workerId || !submitResult) return;
    setStartingCover(true);
    setCoverError(null);
    try {
      await activatePolicy({
        worker_id: workerId,
        premium: Number(submitResult.price.weekly_premium),
        risk_score: Number(submitResult.price.risk_score),
      });
      setCoverStarted(true);
    } catch (err) {
      setCoverError(err instanceof Error ? err.message : "Could not start cover.");
    } finally {
      setStartingCover(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <LoaderCircle className="size-8 animate-spin text-forest" />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-xl px-4 py-8 sm:py-12">
      {animState !== "idle" && (
        <VerificationAnimation
          status={animState}
          steps={animSteps}
          errorMessage={animError}
          onRetry={() => handleSubmit()}
          onDone={handleAnimDone}
        />
      )}

      <div className="mb-6 flex items-center justify-between gap-2">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">{t("checkin.title")}</h1>
          <p className="mt-1 text-sm text-muted">{t("checkin.subtitle")}</p>
        </div>
        <div className="flex items-center gap-2">
          <LanguageToggle />
          <TalkToSomeoneButton screen="weekly_checkin" />
        </div>
      </div>

      {showPrice && submitResult ? (
        <div className="space-y-5">
          {submitResult.notes.length > 0 && (
            <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
              <div className="flex items-center gap-2 font-semibold">
                <AlertCircle className="size-4 text-amber-700" />
                <span>
                  {submitResult.result === "needs_quick_look"
                    ? "A person on our team will take a quick look within 24 hours. Your cover continues meanwhile."
                    : "A small note on your numbers"}
                </span>
              </div>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-xs">
                {submitResult.notes.map((n, i) => (
                  <li key={i}>{n}</li>
                ))}
              </ul>
            </div>
          )}

          {submitResult.released_claims > 0 && (
            <div className="flex items-center gap-2 rounded-2xl border border-forest/25 bg-forest/5 p-4 text-sm font-semibold text-forest">
              <CheckCircle2 className="size-5" />
              <span>
                {submitResult.released_claims} held claim(s) released and sent for payout.
              </span>
            </div>
          )}

          {coverError && (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
              {coverError}
            </div>
          )}

          <PriceBreakdownCard
            weeklyPremium={submitResult.price.weekly_premium}
            breakdown={submitResult.price.breakdown}
            onStartCover={handleStartCover}
            startingCover={startingCover}
            coverStarted={coverStarted}
          />

          <button
            type="button"
            onClick={() => setShowPrice(false)}
            className="w-full text-center text-xs font-semibold text-muted underline hover:text-ink"
          >
            Edit check-in numbers
          </button>
        </div>
      ) : (
        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-3xl border border-ink/10 bg-paper p-6 shadow-soft sm:p-8"
        >
          {weekStart && weekEnd && (
            <div className="flex items-center gap-2 rounded-2xl bg-cream/60 px-4 py-2.5 text-xs font-semibold text-ink">
              <Calendar className="size-4 text-forest" />
              <span>
                Week covered: {weekStart} to {weekEnd}
              </span>
            </div>
          )}

          {formError && (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
              {formError}
            </div>
          )}

          <button
            type="button"
            onClick={() => {
              setDaysWorked("0");
              setLowestDay("0");
              setHighestDay("0");
              setTotalEarned("0");
            }}
            className={`w-full rounded-2xl border py-3 text-sm font-semibold transition ${
              daysWorked === "0"
                ? "border-forest bg-forest/10 text-forest"
                : "border-ink/15 bg-paper text-muted hover:bg-cream hover:text-ink"
            }`}
          >
            {t("checkin.noWork")}
          </button>

          <div>
            <label className="block text-xs font-semibold text-muted">
              Days worked last week (0 to 7)
            </label>
            <input
              type="number"
              inputMode="numeric"
              min={0}
              max={7}
              value={daysWorked}
              onChange={(e) => setDaysWorked(e.target.value)}
              className={`${inputClass} mt-1.5`}
            />
          </div>

          {Number(daysWorked) > 0 && (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-muted">
                    Lowest day&apos;s earnings (₹)
                  </label>
                  <input
                    type="number"
                    inputMode="decimal"
                    min={0}
                    max={5000}
                    value={lowestDay}
                    onChange={(e) => setLowestDay(e.target.value)}
                    className={`${inputClass} mt-1.5`}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-muted">
                    Highest day&apos;s earnings (₹)
                  </label>
                  <input
                    type="number"
                    inputMode="decimal"
                    min={0}
                    max={5000}
                    value={highestDay}
                    onChange={(e) => setHighestDay(e.target.value)}
                    className={`${inputClass} mt-1.5`}
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-muted">
                  Total earned this week (₹)
                </label>
                <input
                  type="number"
                  inputMode="decimal"
                  min={0}
                  value={totalEarned}
                  onChange={(e) => setTotalEarned(e.target.value)}
                  className={`${inputClass} mt-1.5`}
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-muted">
                  Average hours per day (1 to 16)
                </label>
                <input
                  type="number"
                  inputMode="decimal"
                  min={1}
                  max={16}
                  step="0.5"
                  value={avgHours}
                  onChange={(e) => setAvgHours(e.target.value)}
                  className={`${inputClass} mt-1.5`}
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-muted">
                  Earnings screenshot (optional)
                </label>
                <label className="mt-1.5 flex cursor-pointer items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-ink/15 bg-cream/30 p-4 text-sm font-semibold text-muted hover:border-forest hover:text-ink">
                  <Upload className="size-4 text-forest" />
                  <span>{screenshotName || "Upload app earnings screenshot"}</span>
                  <input
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={async (e) => {
                      const f = e.target.files?.[0];
                      if (f) {
                        setScreenshotName(f.name);
                        setScreenshotDataUrl(await readFileAsDataUrl(f));
                      }
                    }}
                  />
                </label>
              </div>
            </>
          )}

          <Button type="submit" className="w-full justify-center py-4 text-base shadow-sm">
            {t("checkin.submit")}
          </Button>
        </form>
      )}
    </div>
  );
}
