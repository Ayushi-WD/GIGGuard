"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  decideCheckin,
  decideVerification,
  getAdminVerifications,
  getPrivateFileUrl,
} from "@/lib/api";
import type { AdminVerificationsResponse } from "@/lib/types";

export function AdminVerificationQueue() {
  const [data, setData] = useState<AdminVerificationsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [reasonMap, setReasonMap] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    getAdminVerifications()
      .then(setData)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Could not load verification queue."),
      )
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    let active = true;
    getAdminVerifications()
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Could not load verification queue.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleProfileDecision(
    workerId: string,
    decision: "approve" | "ask_for_change" | "reject",
  ) {
    const reason = reasonMap[workerId]?.trim() || "";
    if (decision !== "approve" && !reason) {
      setError("Please write a short reason in plain words before asking for a change or rejecting.");
      return;
    }
    setBusyId(workerId);
    setError(null);
    try {
      await decideVerification(workerId, decision, reason || undefined);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save decision.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleCheckinDecision(
    checkinId: string,
    decision: "approve" | "ask_for_change" | "reject",
  ) {
    const reason = reasonMap[checkinId]?.trim() || "";
    setBusyId(checkinId);
    setError(null);
    try {
      await decideCheckin(checkinId, decision, reason || undefined);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save check-in decision.");
    } finally {
      setBusyId(null);
    }
  }

  const profileCount = data?.profiles.length ?? 0;
  const checkinCount = data?.checkins.length ?? 0;

  return (
    <section className="rounded-3xl border border-ink/10 bg-paper p-6 shadow-soft">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <ShieldCheck className="size-5 text-forest" />
            <h2 className="font-display text-lg font-bold text-ink">
              Verification Queue (V2)
            </h2>
            <span className="rounded-full bg-forest/10 px-2.5 py-0.5 text-xs font-semibold text-forest">
              {profileCount} profiles · {checkinCount} check-ins
            </span>
          </div>
          <p className="mt-1 text-xs text-muted">
            Oldest requests appear first. Target decision time is under 24 hours.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded-full border border-ink/15 px-3 py-1.5 text-xs font-semibold text-ink hover:bg-cream"
        >
          <RefreshCw className="size-3.5" />
          <span>Refresh</span>
        </button>
      </div>

      {error && (
        <div className="mt-4 rounded-2xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-8">
          <LoaderCircle className="size-6 animate-spin text-forest" />
        </div>
      ) : profileCount === 0 && checkinCount === 0 ? (
        <p className="mt-4 rounded-2xl bg-cream/50 p-4 text-center text-sm text-muted">
          No profiles or flagged check-ins waiting for review.
        </p>
      ) : (
        <div className="mt-5 space-y-5">
          {data?.profiles.map((p) => (
            <div
              key={p.worker_id}
              className={`rounded-2xl border p-4 ${
                p.overdue_24h || p.is_oldest
                  ? "border-amber-300 bg-amber-50/40"
                  : "border-ink/10 bg-cream/30"
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="font-semibold text-ink">{p.full_name}</h3>
                    {p.is_oldest && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-200/80 px-2 py-0.5 text-[11px] font-semibold text-amber-900">
                        <Clock className="size-3" /> Oldest
                      </span>
                    )}
                    {p.overdue_24h && (
                      <span className="rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-semibold text-red-800">
                        &gt; 24h
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-xs text-muted">
                    {p.city} · {p.platform} (ID: {p.partner_id || "—"}) ·{" "}
                    {p.months_on_platform ?? 0} months · Aadhaar: XXXX-XXXX-
                    {p.aadhaar_last4 || "----"} ({p.aadhaar_result || "pending"})
                  </p>
                  <p className="mt-0.5 text-xs text-muted">
                    Phone: {p.phone_number || "—"} · DOB: {p.date_of_birth || "—"}
                  </p>
                </div>
              </div>

              <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                {p.selfie_ref && (
                  <div className="rounded-xl border border-ink/10 bg-paper p-2">
                    <p className="mb-1 text-[11px] font-semibold text-muted">Selfie</p>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={getPrivateFileUrl(p.selfie_ref)}
                      alt="Worker selfie"
                      className="max-h-36 rounded-lg object-cover"
                    />
                  </div>
                )}
                {p.platform_proof_ref && (
                  <div className="rounded-xl border border-ink/10 bg-paper p-2">
                    <p className="mb-1 text-[11px] font-semibold text-muted">
                      Platform Screenshot
                    </p>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={getPrivateFileUrl(p.platform_proof_ref)}
                      alt="Platform proof"
                      className="max-h-36 rounded-lg object-cover"
                    />
                  </div>
                )}
              </div>

              <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
                <input
                  type="text"
                  value={reasonMap[p.worker_id] || ""}
                  onChange={(e) =>
                    setReasonMap((prev) => ({ ...prev, [p.worker_id]: e.target.value }))
                  }
                  placeholder="Plain-word reason (required if asking for change or rejecting)"
                  className="flex-1 rounded-xl border border-ink/15 bg-paper px-3 py-2 text-xs text-ink outline-none focus:border-forest"
                />
                <div className="flex gap-2">
                  <Button
                    type="button"
                    disabled={busyId === p.worker_id}
                    onClick={() => handleProfileDecision(p.worker_id, "approve")}
                    className="px-3 py-2 text-xs"
                  >
                    <CheckCircle2 className="size-3.5" />
                    <span>Approve</span>
                  </Button>
                  <button
                    type="button"
                    disabled={busyId === p.worker_id}
                    onClick={() => handleProfileDecision(p.worker_id, "ask_for_change")}
                    className="inline-flex items-center gap-1 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                  >
                    <AlertCircle className="size-3.5" />
                    <span>Ask for a change</span>
                  </button>
                  <button
                    type="button"
                    disabled={busyId === p.worker_id}
                    onClick={() => handleProfileDecision(p.worker_id, "reject")}
                    className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-800 hover:bg-red-100"
                  >
                    <XCircle className="size-3.5" />
                    <span>Reject</span>
                  </button>
                </div>
              </div>
            </div>
          ))}

          {data?.checkins.map((c) => (
            <div
              key={c.checkin_id}
              className="rounded-2xl border border-amber-200 bg-amber-50/30 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-ink">
                    Weekly Check-in: {c.worker_name} ({c.city})
                  </h3>
                  <p className="text-xs text-muted">
                    {c.week_start} to {c.week_end} · {c.days_worked} days · Total ₹
                    {c.total_earned} · Checked ₹{c.checked_income_used}/day
                  </p>
                </div>
                <span className="rounded-full bg-amber-200/70 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900">
                  Needs a quick look
                </span>
              </div>
              {c.notes.length > 0 && (
                <ul className="mt-2 list-disc pl-5 text-xs text-amber-900">
                  {c.notes.map((n, i) => (
                    <li key={i}>{n}</li>
                  ))}
                </ul>
              )}
              <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
                <input
                  type="text"
                  value={reasonMap[c.checkin_id] || ""}
                  onChange={(e) =>
                    setReasonMap((prev) => ({ ...prev, [c.checkin_id]: e.target.value }))
                  }
                  placeholder="Optional note for worker"
                  className="flex-1 rounded-xl border border-ink/15 bg-paper px-3 py-2 text-xs text-ink outline-none focus:border-forest"
                />
                <div className="flex gap-2">
                  <Button
                    type="button"
                    disabled={busyId === c.checkin_id}
                    onClick={() => handleCheckinDecision(c.checkin_id, "approve")}
                    className="px-3 py-2 text-xs"
                  >
                    Approve
                  </Button>
                  <button
                    type="button"
                    disabled={busyId === c.checkin_id}
                    onClick={() => handleCheckinDecision(c.checkin_id, "ask_for_change")}
                    className="rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                  >
                    Ask for a change
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
