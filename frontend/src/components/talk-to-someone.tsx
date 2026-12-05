"use client";

import { useState } from "react";
import { CheckCircle2, LoaderCircle, PhoneCall, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { requestSupportCallback } from "@/lib/api";
import { useLang } from "@/lib/i18n";

export function TalkToSomeoneButton({
  screen,
  defaultPhone = "",
  className = "",
}: {
  screen: string;
  defaultPhone?: string;
  className?: string;
}) {
  const { t } = useLang();
  const [open, setOpen] = useState(false);
  const [phone, setPhone] = useState(defaultPhone);
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(false);
  const [sentMessage, setSentMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit() {
    setLoading(true);
    setError(null);
    try {
      const res = await requestSupportCallback({
        phone_number: phone.trim() || undefined,
        screen,
        note: note.trim() || undefined,
      });
      setSentMessage(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send request.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={() => {
          setOpen(true);
          setSentMessage(null);
          setError(null);
        }}
        className={`inline-flex items-center gap-2 rounded-full border border-ink/15 bg-paper px-4 py-2 text-xs font-semibold text-ink shadow-sm transition hover:border-forest hover:text-forest ${className}`}
      >
        <PhoneCall className="size-3.5 text-forest" />
        <span>{t("talk.button")}</span>
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-3xl border border-ink/10 bg-paper p-6 shadow-xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="font-display text-lg font-bold text-ink">
                  {t("talk.title")}
                </h2>
                <p className="mt-1 text-sm text-muted">{t("talk.desc")}</p>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-full p-1 text-muted hover:bg-cream hover:text-ink"
                aria-label="Close"
              >
                <X className="size-5" />
              </button>
            </div>

            {sentMessage ? (
              <div className="mt-5 rounded-2xl border border-forest/20 bg-forest/5 p-4 text-sm text-ink">
                <div className="flex items-center gap-2 font-semibold text-forest">
                  <CheckCircle2 className="size-5" />
                  <span>Call-back requested</span>
                </div>
                <p className="mt-2 text-muted">{sentMessage}</p>
                <Button
                  type="button"
                  onClick={() => setOpen(false)}
                  className="mt-4 w-full"
                >
                  Done
                </Button>
              </div>
            ) : (
              <div className="mt-5 space-y-4">
                {error && (
                  <p className="rounded-xl bg-red-50 px-3 py-2 text-xs text-red-700">
                    {error}
                  </p>
                )}
                <div>
                  <label className="block text-xs font-semibold text-muted">
                    {t("talk.phone")}
                  </label>
                  <input
                    type="tel"
                    inputMode="numeric"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="9876543210"
                    className="mt-1.5 w-full rounded-2xl border border-ink/15 bg-cream/40 px-4 py-3 text-base text-ink outline-none focus:border-forest"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-muted">
                    {t("talk.note")}
                  </label>
                  <textarea
                    rows={3}
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    placeholder="e.g. Need help with my partner screenshot"
                    className="mt-1.5 w-full rounded-2xl border border-ink/15 bg-cream/40 px-4 py-3 text-sm text-ink outline-none focus:border-forest"
                  />
                </div>
                <Button type="button" onClick={handleSubmit} disabled={loading} className="w-full py-3">
                  {loading ? (
                    <LoaderCircle className="size-4 animate-spin" />
                  ) : (
                    <PhoneCall className="size-4" />
                  )}
                  <span>{t("talk.send")}</span>
                </Button>
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
}
