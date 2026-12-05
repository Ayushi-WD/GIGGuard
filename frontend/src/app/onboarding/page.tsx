"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Camera,
  CheckCircle2,
  Clock,
  LoaderCircle,
  PhoneCall,
  Plus,
  ShieldCheck,
  Trash2,
  Upload,
} from "lucide-react";

import { TalkToSomeoneButton } from "@/components/talk-to-someone";
import { Button } from "@/components/ui/button";
import {
  getProfileStatus,
  saveActivationStep,
  sendPhoneOtp,
  submitActivationProfile,
  uploadPlatformProofV2,
  uploadSelfieV2,
  verifyAadhaarV2,
  verifyPhoneOtp,
} from "@/lib/api";
import { LanguageToggle } from "@/lib/i18n";
import { getAuthUser, saveAuthUser } from "@/lib/storage";
import type { NomineeInput, Platform, ProfileStatus } from "@/lib/types";
import { OTHER_PLATFORM_LABEL } from "@/lib/types";

const STEP_TITLES = [
  "About you",
  "Work",
  "Identity",
  "Selfie",
  "Person we can contact",
  "Review and consent",
  "Submit",
];

const SUPPORTED_CITIES = [
  "Mumbai",
  "Delhi",
  "Bengaluru",
  "Hyderabad",
  "Chennai",
  "Kolkata",
  "Pune",
  "Ahmedabad",
  "Jaipur",
  "Lucknow",
];

const PLATFORMS = ["Swiggy", "Zomato", "Zepto"] as const;

const PLATFORM_CHIPS: Record<string, string> = {
  Swiggy: "bg-orange-500/10 text-orange-700 border-orange-500/20",
  Zomato: "bg-red-500/10 text-red-700 border-red-500/20",
  Zepto: "bg-purple-500/10 text-purple-700 border-purple-500/20",
};

const inputClass =
  "w-full rounded-2xl border border-ink/15 bg-cream/40 px-4 py-3 text-base font-medium text-ink outline-none transition focus:border-forest focus:bg-paper focus:ring-2 focus:ring-forest/15";

const selectClass =
  "w-full rounded-2xl border border-ink/15 bg-paper px-4 py-3 text-base font-medium text-ink outline-none appearance-none transition focus:border-forest focus:bg-cream focus:ring-2 focus:ring-forest/15 cursor-pointer bg-[url('data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 fill=%22none%22 viewBox=%220 0 24 24%22 stroke=%22%230e7c72%22><path stroke-linecap=%22round%22 stroke-linejoin=%22round%22 stroke-width=%222%22 d=%22M19 9l-7 7-7-7%22 /></svg>')] bg-no-repeat bg-right-3 center bg-[length:20px_20px]";

function readFileAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("Could not read file"));
    reader.readAsDataURL(file);
  });
}

export default function OnboardingPage() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [profileStatus, setProfileStatus] = useState<ProfileStatus>("account_created");
  const [statusReason, setStatusReason] = useState<string | null>(null);

  // Step 1: About you
  const [fullName, setFullName] = useState("");
  const [dob, setDob] = useState("");
  const [phone, setPhone] = useState("");
  const [phoneCode, setPhoneCode] = useState("");
  const [phoneOtpSent, setPhoneOtpSent] = useState(false);
  const [phoneDemoCode, setPhoneDemoCode] = useState<string | null>(null);
  const [phoneVerified, setPhoneVerified] = useState(false);
  const [email, setEmail] = useState("");
  const [gender, setGender] = useState("Prefer not to say");
  const [maritalStatus, setMaritalStatus] = useState("Prefer not to say");

  // Step 2: Work
  const [city, setCity] = useState("Mumbai");
  const [monthsOnPlatform, setMonthsOnPlatform] = useState("6");
  const [platforms, setPlatforms] = useState<string[]>(["Swiggy"]);
  const [customPlatform, setCustomPlatform] = useState("");
  const [partnerId, setPartnerId] = useState("");
  const [platformProofRef, setPlatformProofRef] = useState<string | null>(null);

  // Step 3: Identity (Aadhaar)
  const [aadhaarInput, setAadhaarInput] = useState("");
  const [aadhaarOtpSent, setAadhaarOtpSent] = useState(false);
  const [aadhaarOtp, setAadhaarOtp] = useState("");
  const [aadhaarLast4, setAadhaarLast4] = useState<string | null>(null);
  const [aadhaarVerified, setAadhaarVerified] = useState(false);

  // Step 4: Selfie
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [cameraOpen, setCameraOpen] = useState(false);
  const [selfiePreview, setSelfiePreview] = useState<string | null>(null);
  const [selfieRef, setSelfieRef] = useState<string | null>(null);

  // Step 5: Person we can contact (1 or 2)
  const [nominees, setNominees] = useState<NomineeInput[]>([
    {
      name: "",
      relationship: "Spouse",
      phone: "",
      date_of_birth: "",
      share_percentage: 100,
    },
  ]);

  // Step 6: Consent
  const [consentDataUsage, setConsentDataUsage] = useState(false);
  const [consentRetention, setConsentRetention] = useState(false);

  useEffect(() => {
    const auth = getAuthUser();
    if (!auth?.token) {
      router.replace("/login?tab=signup");
      return;
    }

    getProfileStatus()
      .then((res) => {
        setProfileStatus(res.profile_status);
        setStatusReason(res.status_reason);
        const d = res.saved_data || {};
        if (d.full_name || res.full_name) setFullName(String(d.full_name || res.full_name || ""));
        if (d.email || res.email) setEmail(String(d.email || res.email || ""));
        if (d.date_of_birth) setDob(String(d.date_of_birth));
        if (d.phone_number) setPhone(String(d.phone_number));
        if (d.phone_verified) setPhoneVerified(Boolean(d.phone_verified));
        if (d.gender) setGender(String(d.gender));
        if (d.marital_status) setMaritalStatus(String(d.marital_status));
        if (d.city) setCity(String(d.city));
        if (d.months_on_platform !== undefined) setMonthsOnPlatform(String(d.months_on_platform));
        if (d.platforms) {
          const arr = Array.isArray(d.platforms) ? d.platforms : String(d.platforms).split(",").map(s => s.trim()).filter(Boolean);
          if (arr.length > 0) setPlatforms(arr);
        } else if (d.platform) {
          setPlatforms([String(d.platform)]);
        }
        if (d.partner_id) setPartnerId(String(d.partner_id));
        if (d.platform_proof_ref) setPlatformProofRef(String(d.platform_proof_ref));
        if (d.aadhaar_last4) setAadhaarLast4(String(d.aadhaar_last4));
        if (d.aadhaar_verified) setAadhaarVerified(Boolean(d.aadhaar_verified));
        if (d.selfie_ref) setSelfieRef(String(d.selfie_ref));
        if (Array.isArray(d.nominees) && d.nominees.length > 0) {
          setNominees(d.nominees as NomineeInput[]);
        }
        if (d.consent_accepted) {
          setConsentDataUsage(true);
          setConsentRetention(true);
        }
        if (res.profile_status === "in_progress" && res.activation_step) {
          setStep(Math.min(7, Math.max(1, res.activation_step)));
        }
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [router]);

  async function handleSendPhoneCode() {
    setError(null);
    setSaving(true);
    try {
      const res = await sendPhoneOtp(phone);
      setPhoneOtpSent(true);
      setPhoneDemoCode(res.demo_code);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send code.");
    } finally {
      setSaving(false);
    }
  }

  async function handleVerifyPhoneCode() {
    setError(null);
    setSaving(true);
    try {
      await verifyPhoneOtp(phone, phoneCode);
      setPhoneVerified(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Code didn't match.");
    } finally {
      setSaving(false);
    }
  }

  async function handleUploadProof(file: File) {
    setError(null);
    setSaving(true);
    try {
      const dataUrl = await readFileAsDataUrl(file);
      const res = await uploadPlatformProofV2(dataUrl);
      setPlatformProofRef(res.platform_proof_ref);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not upload screenshot.");
    } finally {
      setSaving(false);
    }
  }

  async function handleAadhaarStep() {
    setError(null);
    setSaving(true);
    try {
      const res = await verifyAadhaarV2(
        aadhaarInput,
        aadhaarOtpSent ? aadhaarOtp : undefined,
      );
      setAadhaarLast4(res.aadhaar_last4);
      if (!aadhaarOtpSent) {
        setAadhaarOtpSent(true);
      } else if (res.verified) {
        setAadhaarVerified(true);
        setAadhaarInput("");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Identity check failed.");
    } finally {
      setSaving(false);
    }
  }

  async function startCamera() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" } });
      setCameraOpen(true);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.play().catch(() => {});
        }
      }, 50);
    } catch {
      setError("Camera unavailable. You can upload a clear selfie photo instead.");
    }
  }

  async function captureSelfie() {
    if (!videoRef.current) return;
    const canvas = document.createElement("canvas");
    canvas.width = videoRef.current.videoWidth || 480;
    canvas.height = videoRef.current.videoHeight || 360;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.85);
    const stream = videoRef.current.srcObject as MediaStream | null;
    stream?.getTracks().forEach((t) => t.stop());
    setCameraOpen(false);
    await uploadSelfieData(dataUrl);
  }

  async function uploadSelfieData(dataUrl: string) {
    setError(null);
    setSaving(true);
    try {
      const res = await uploadSelfieV2(dataUrl);
      setSelfiePreview(dataUrl);
      setSelfieRef(res.selfie_ref);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save selfie.");
    } finally {
      setSaving(false);
    }
  }

  async function saveAndNext() {
    setError(null);
    setSaving(true);
    try {
      if (step === 1) {
        if (!fullName.trim() || !dob || !phoneVerified) {
          setError("Please fill your name, date of birth, and verify your phone number.");
          setSaving(false);
          return;
        }
        await saveActivationStep(1, {
          full_name: fullName.trim(),
          date_of_birth: dob,
          phone_number: phone.trim(),
          email: email.trim(),
          gender,
          marital_status: maritalStatus,
        });
      } else if (step === 2) {
        if (!partnerId.trim() || !platformProofRef) {
          setError("Please enter your partner ID and upload your partner app screenshot.");
          setSaving(false);
          return;
        }
        await saveActivationStep(2, {
          city,
          months_on_platform: Number(monthsOnPlatform) || 0,
          platforms,
          platform: platforms[0] || "Swiggy",
          partner_id: partnerId.trim(),
        });
      } else if (step === 3) {
        if (!aadhaarVerified) {
          setError("Please complete the identity check before continuing.");
          setSaving(false);
          return;
        }
        await saveActivationStep(3, { aadhaar_verified: true });
      } else if (step === 4) {
        if (!selfieRef) {
          setError("Please take or upload a clear selfie.");
          setSaving(false);
          return;
        }
        await saveActivationStep(4, { selfie_verified: true });
      } else if (step === 5) {
        const shareSum = nominees.reduce((acc, n) => acc + Number(n.share_percentage || 0), 0);
        if (
          nominees.some((n) => !n.name.trim() || !n.phone.trim() || !n.date_of_birth) ||
          shareSum !== 100
        ) {
          setError("Please fill all fields and make sure shares add up to 100%.");
          setSaving(false);
          return;
        }
        await saveActivationStep(5, { nominees });
      } else if (step === 6) {
        if (!consentDataUsage || !consentRetention) {
          setError("Please read and tick both consent boxes to continue.");
          setSaving(false);
          return;
        }
        await saveActivationStep(6, { consent_accepted: true });
      }
      setStep((s) => Math.min(7, s + 1));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save this step.");
    } finally {
      setSaving(false);
    }
  }

  async function handleFinalSubmit() {
    setError(null);
    setSaving(true);
    try {
      const res = await submitActivationProfile();
      setProfileStatus(res.profile_status);
      const auth = getAuthUser();
      if (auth && res.worker_id) {
        saveAuthUser({ ...auth, worker_id: res.worker_id });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit your profile.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <LoaderCircle className="size-8 animate-spin text-forest" />
      </div>
    );
  }

  if (profileStatus === "under_review") {
    return (
      <div className="mx-auto max-w-xl px-4 py-12">
        <div className="rounded-3xl border border-ink/10 bg-paper p-8 text-center shadow-soft">
          <div className="mx-auto inline-flex size-16 items-center justify-center rounded-full bg-forest/10 text-forest">
            <Clock className="size-8" />
          </div>
          <h1 className="mt-5 font-display text-2xl font-bold text-ink">
            We&apos;re checking your details
          </h1>
          <p className="mt-2 text-base text-muted">
            It usually takes less than a day, and we&apos;ll message you as soon as your profile is ready.
          </p>
          <div className="mt-6 flex flex-col items-center gap-3">
            <Button type="button" onClick={() => router.push("/")} className="w-full justify-center py-3">
              Go to Home
            </Button>
            <TalkToSomeoneButton screen="under_review" defaultPhone={phone} />
          </div>
        </div>
      </div>
    );
  }

  if (profileStatus === "active") {
    const auth = getAuthUser();
    return (
      <div className="mx-auto max-w-xl px-4 py-12">
        <div className="rounded-3xl border border-forest/20 bg-paper p-8 text-center shadow-soft">
          <CheckCircle2 className="mx-auto size-12 text-forest" />
          <h1 className="mt-4 font-display text-2xl font-bold text-ink">
            Your profile is active
          </h1>
          <p className="mt-2 text-sm text-muted">
            Complete your weekly check-in to see this week&apos;s price and start cover.
          </p>
          <Button
            type="button"
            onClick={() => router.push(auth?.worker_id ? "/checkin" : "/dashboard")}
            className="mt-6 w-full justify-center py-3"
          >
            Go to Weekly Check-in
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-xl px-4 py-8 sm:py-12">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-forest">
            Step {step} of 7 · {STEP_TITLES[step - 1]}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <LanguageToggle />
          <TalkToSomeoneButton screen={`onboarding_step_${step}`} defaultPhone={phone} />
        </div>
      </div>

      <div className="mb-6 h-2 w-full overflow-hidden rounded-full bg-ink/10">
        <div
          className="h-full rounded-full bg-forest transition-all"
          style={{ width: `${(step / 7) * 100}%` }}
        />
      </div>

      {profileStatus === "needs_attention" && statusReason && (
        <div className="mb-5 flex items-start gap-3 rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          <AlertCircle className="mt-0.5 size-5 shrink-0 text-amber-700" />
          <div>
            <p className="font-semibold">One thing to fix:</p>
            <p className="mt-0.5">{statusReason}</p>
          </div>
        </div>
      )}

      {error && (
        <div className="mb-5 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </div>
      )}

      <div className="rounded-3xl border border-ink/10 bg-paper p-6 shadow-soft sm:p-8">
        {step === 1 && (
          <div className="space-y-4">
            <h1 className="font-display text-xl font-bold text-ink">About you</h1>
            <div>
              <label className="block text-xs font-semibold text-muted">Full name</label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className={`${inputClass} mt-1.5`}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-muted">Date of birth (18+)</label>
              <input
                type="date"
                value={dob}
                onChange={(e) => setDob(e.target.value)}
                className={`${inputClass} mt-1.5`}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-muted">Phone number</label>
              <div className="mt-1.5 flex gap-2">
                <input
                  type="tel"
                  inputMode="numeric"
                  value={phone}
                  onChange={(e) => {
                    setPhone(e.target.value);
                    setPhoneVerified(false);
                  }}
                  placeholder="9876543210"
                  className={inputClass}
                />
                <Button type="button" onClick={handleSendPhoneCode} disabled={saving || phoneVerified}>
                  {phoneVerified ? "Verified" : "Send code"}
                </Button>
              </div>
              {phoneOtpSent && !phoneVerified && (
                <div className="mt-3 rounded-2xl border border-forest/20 bg-forest/5 p-4 shadow-sm">
                  <div className="flex items-start gap-3 mb-3">
                    <div className="mt-0.5 size-5 text-forest">
                      <PhoneCall className="size-5" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-ink">Verification code sent</p>
                      <p className="text-xs text-muted">
                        We&apos;ve sent a 6-digit code to {phone}. Check your phone or the
                        server console logs for the code.
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 rounded-xl border border-forest/30 bg-paper p-3">
                    <span className="text-xs font-semibold uppercase tracking-wider text-forest/70">
                      Code
                    </span>
                    <span className="text-sm font-mono font-bold text-forest">
                      {phoneDemoCode ?? "——— ———"}
                    </span>
                  </div>
                  <p className="mt-2 text-xs text-muted">
                    Enter the code below to verify your phone number.
                  </p>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      inputMode="numeric"
                      maxLength={6}
                      value={phoneCode}
                      onChange={(e) => setPhoneCode(e.target.value)}
                      placeholder="123456"
                      className={inputClass}
                    />
                    <Button type="button" onClick={handleVerifyPhoneCode} disabled={saving}>
                      Check
                    </Button>
                  </div>
                </div>
              )}
            </div>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-muted">Gender (optional)</label>
                <select
                  value={gender}
                  onChange={(e) => setGender(e.target.value)}
                  className={`${selectClass} mt-1.5`}
                >
                  <option>Prefer not to say</option>
                  <option>Male</option>
                  <option>Female</option>
                  <option>Other</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-muted">Marital status (optional)</label>
                <select
                  value={maritalStatus}
                  onChange={(e) => setMaritalStatus(e.target.value)}
                  className={`${selectClass} mt-1.5`}
                >
                  <option>Prefer not to say</option>
                  <option>Single</option>
                  <option>Married</option>
                </select>
              </div>
            </div>
            <p className="text-xs text-muted">
              Gender and marital status are never used to set your weekly price.
            </p>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-4">
            <h1 className="font-display text-xl font-bold text-ink">Your delivery work</h1>
            <div>
              <label className="block text-xs font-semibold text-muted">City</label>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className={`${selectClass} mt-1.5`}
              >
                {SUPPORTED_CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-muted">Months on the platform</label>
              <input
                type="number"
                inputMode="numeric"
                min={0}
                value={monthsOnPlatform}
                onChange={(e) => setMonthsOnPlatform(e.target.value)}
                className={`${inputClass} mt-1.5`}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-muted">Platform(s)</label>
              <div className="mt-1.5 space-y-3">
                {/* Selected platform chips */}
                <div className="flex flex-wrap gap-2">
                  {platforms.map((p, idx) => {
                    const chipColor = PLATFORM_CHIPS[p] ?? "border-ink/15 bg-ink/10 text-ink";
                    return (
                      <span
                        key={idx}
                        className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${chipColor}`}
                      >
                        {p}
                        <button
                          type="button"
                          onClick={() => {
                            const next = platforms.filter((_, i) => i !== idx);
                            setPlatforms(next.length > 0 ? next : ["Swiggy"]);
                          }}
                          className="ml-1 p-0.5 text-ink/40 hover:text-danger hover:bg-danger/5 rounded-sm transition"
                          aria-label={`Remove ${p}`}
                        >
                          ×
                        </button>
                      </span>
                    );
                  })}
                </div>

                {/* Add platform dropdown */}
                <div className="mt-2">
                  <label className="block text-[11px] font-semibold uppercase tracking-wider text-muted mb-1.5">
                    Add another platform
                  </label>
                  <select
                    value=""
                    onChange={(e) => {
                      const val = e.target.value;
                      if (val === OTHER_PLATFORM_LABEL) {
                        setCustomPlatform("");
                      } else if (val && !platforms.includes(val)) {
                        setPlatforms([...platforms, val]);
                      }
                      e.target.value = "";
                    }}
                    className={selectClass}
                  >
                    <option value="" disabled>
                      Choose platform…
                    </option>
                    {PLATFORMS.map((p) => (
                      <option key={p} value={p}>
                        {p}
                      </option>
                    ))}
                    <option value={OTHER_PLATFORM_LABEL}>{OTHER_PLATFORM_LABEL}</option>
                  </select>

                  {/* Custom platform input when "Others" is chosen */}
                  {customPlatform || (
                    <>
                      <div className="mt-2">
                        <input
                          type="text"
                          value={customPlatform}
                          onChange={(e) => setCustomPlatform(e.target.value.trim())}
                          placeholder="e.g. Blinkit, Dunzo, Uber"
                          className={inputClass}
                        />
                      </div>
                      <div className="mt-2">
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          onClick={() => {
                            const name = customPlatform.trim();
                            if (!name) return;
                            if (platforms.includes(name)) {
                              setCustomPlatform("");
                              return;
                            }
                            setPlatforms([...platforms, name]);
                            setCustomPlatform("");
                          }}
                          disabled={!customPlatform.trim()}
                        >
                          Add platform
                        </Button>
                      </div>
                    </>
                  )}
                </div>
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-muted">Partner ID</label>
              <input
                type="text"
                value={partnerId}
                onChange={(e) => setPartnerId(e.target.value)}
                placeholder="e.g. SWG-89231"
                className={`${inputClass} mt-1.5`}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-muted">
                Partner app profile screenshot
              </label>
              <label className="mt-1.5 flex cursor-pointer items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-ink/20 bg-cream/30 p-5 text-sm font-semibold text-ink hover:border-forest">
                <Upload className="size-4 text-forest" />
                <span>{platformProofRef ? "Screenshot uploaded (tap to replace)" : "Upload screenshot"}</span>
                <input
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleUploadProof(f);
                  }}
                />
              </label>
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-4">
            <h1 className="font-display text-xl font-bold text-ink">Identity check</h1>
            <p className="text-sm text-muted">
              Enter your 12-digit Aadhaar number. We only keep the last 4 digits and the check result — never the full number.
            </p>
            {aadhaarVerified ? (
              <div className="rounded-2xl border border-forest/25 bg-forest/5 p-4 text-sm text-forest">
                <p className="font-semibold">Identity check complete</p>
                <p className="mt-1">Masked number: XXXX-XXXX-{aadhaarLast4}</p>
              </div>
            ) : (
              <>
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={14}
                  value={aadhaarInput}
                  onChange={(e) => setAadhaarInput(e.target.value)}
                  placeholder="12-digit number"
                  className={inputClass}
                />
                {aadhaarOtpSent && (
                  <div className="space-y-3 rounded-2xl border border-forest/20 bg-forest/5 p-4 shadow-sm">
                    <div className="flex items-start gap-3">
                      <div className="mt-0.5 size-5 text-forest">
                        <PhoneCall className="size-5" />
                      </div>
                      <div>
                        <p className="text-sm font-semibold text-ink">Identity check code sent</p>
                        <p className="text-xs text-muted">
                          Enter the 6-digit code for XXXX-XXXX-{aadhaarLast4}. Prototype code:
                          <span className="font-mono font-bold text-forest">123456</span>
                        </p>
                      </div>
                    </div>
                    <input
                      type="text"
                      inputMode="numeric"
                      maxLength={6}
                      value={aadhaarOtp}
                      onChange={(e) => setAadhaarOtp(e.target.value)}
                      placeholder="123456"
                      className={inputClass}
                    />
                  </div>
                )}
                <Button type="button" onClick={handleAadhaarStep} disabled={saving} className="w-full py-3">
                  {aadhaarOtpSent ? "Verify code" : "Send check code"}
                </Button>
              </>
            )}
          </div>
        )}

        {step === 4 && (
          <div className="space-y-4">
            <h1 className="font-display text-xl font-bold text-ink">Take a selfie</h1>
            <p className="text-sm text-muted">
              A quick photo helps our team confirm it&apos;s really you.
            </p>
            {cameraOpen ? (
              <div className="space-y-3">
                <video ref={videoRef} className="w-full rounded-2xl bg-ink/10" playsInline muted />
                <Button type="button" onClick={captureSelfie} className="w-full py-3">
                  <Camera className="size-4" />
                  <span>Capture selfie</span>
                </Button>
              </div>
            ) : (
              <div className="space-y-3">
                {selfiePreview && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={selfiePreview} alt="Selfie preview" className="mx-auto max-h-56 rounded-2xl object-cover" />
                )}
                {selfieRef && (
                  <p className="text-center text-xs font-semibold text-forest">
                    Selfie uploaded and passed quality check.
                  </p>
                )}
                <Button type="button" onClick={startCamera} className="w-full py-3">
                  <Camera className="size-4" />
                  <span>Open camera</span>
                </Button>
                <label className="flex cursor-pointer items-center justify-center gap-2 rounded-2xl border border-ink/15 bg-paper py-3 text-sm font-semibold text-ink hover:bg-cream">
                  <Upload className="size-4" />
                  <span>Or upload a selfie photo</span>
                  <input
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={async (e) => {
                      const f = e.target.files?.[0];
                      if (f) {
                        const url = await readFileAsDataUrl(f);
                        await uploadSelfieData(url);
                      }
                    }}
                  />
                </label>
              </div>
            )}
          </div>
        )}

        {step === 5 && (
          <div className="space-y-4">
            <h1 className="font-display text-xl font-bold text-ink">Person we can contact</h1>
            <p className="text-sm text-muted">
              Someone we can reach if we cannot reach you. You can add up to two people if their shares add up to 100%.
            </p>
            {nominees.map((nom, idx) => (
              <div key={idx} className="space-y-3 rounded-2xl border border-ink/10 bg-cream/30 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-ink">Contact {idx + 1}</span>
                  {nominees.length > 1 && (
                    <button
                      type="button"
                      onClick={() => {
                        const next = nominees.filter((_, i) => i !== idx);
                        if (next.length === 1) next[0].share_percentage = 100;
                        setNominees(next);
                      }}
                      className="text-xs text-red-600 hover:underline"
                    >
                      <Trash2 className="size-4" />
                    </button>
                  )}
                </div>
                <input
                  type="text"
                  placeholder="Full name"
                  value={nom.name}
                  onChange={(e) => {
                    const copy = [...nominees];
                    copy[idx] = { ...copy[idx], name: e.target.value };
                    setNominees(copy);
                  }}
                  className={inputClass}
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    placeholder="Relationship"
                    value={nom.relationship}
                    onChange={(e) => {
                      const copy = [...nominees];
                      copy[idx] = { ...copy[idx], relationship: e.target.value };
                      setNominees(copy);
                    }}
                    className={inputClass}
                  />
                  <input
                    type="tel"
                    inputMode="numeric"
                    placeholder="Phone"
                    value={nom.phone}
                    onChange={(e) => {
                      const copy = [...nominees];
                      copy[idx] = { ...copy[idx], phone: e.target.value };
                      setNominees(copy);
                    }}
                    className={inputClass}
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="text-[11px] text-muted">Date of birth</label>
                    <input
                      type="date"
                      value={nom.date_of_birth}
                      onChange={(e) => {
                        const copy = [...nominees];
                        copy[idx] = { ...copy[idx], date_of_birth: e.target.value };
                        setNominees(copy);
                      }}
                      className={inputClass}
                    />
                  </div>
                  <div>
                    <label className="text-[11px] text-muted">Share %</label>
                    <input
                      type="number"
                      inputMode="numeric"
                      min={1}
                      max={100}
                      value={nom.share_percentage}
                      onChange={(e) => {
                        const copy = [...nominees];
                        copy[idx] = { ...copy[idx], share_percentage: Number(e.target.value) };
                        setNominees(copy);
                      }}
                      className={inputClass}
                    />
                  </div>
                </div>
              </div>
            ))}
            {nominees.length < 2 && (
              <button
                type="button"
                onClick={() =>
                  setNominees([
                    { ...nominees[0], share_percentage: 50 },
                    { name: "", relationship: "Parent", phone: "", date_of_birth: "", share_percentage: 50 },
                  ])
                }
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest hover:underline"
              >
                <Plus className="size-4" />
                <span>Add a second person (split 100%)</span>
              </button>
            )}
          </div>
        )}

        {step === 6 && (
          <div className="space-y-4">
            <h1 className="font-display text-xl font-bold text-ink">Review and consent</h1>
            <div className="rounded-2xl bg-cream/50 p-4 text-sm space-y-1.5">
              <p><span className="text-muted">Name:</span> <strong>{fullName}</strong></p>
              <p><span className="text-muted">City & work:</span> <strong>{city} · {platforms.join(" · ")} ({partnerId})</strong></p>
              <p><span className="text-muted">Identity check:</span> <strong>XXXX-XXXX-{aadhaarLast4}</strong></p>
              <p><span className="text-muted">Contact person:</span> <strong>{nominees.map((n) => n.name).join(", ")}</strong></p>
            </div>
            <label className="flex items-start gap-3 rounded-2xl border border-ink/10 p-3.5 text-sm">
              <input
                type="checkbox"
                checked={consentDataUsage}
                onChange={(e) => setConsentDataUsage(e.target.checked)}
                className="mt-1 size-4 accent-forest"
              />
              <span>
                I agree to let GIG-Guard use my profile, selfie, and weekly work details only to check eligibility, set my weekly price, and send payouts.
              </span>
            </label>
            <label className="flex items-start gap-3 rounded-2xl border border-ink/10 p-3.5 text-sm">
              <input
                type="checkbox"
                checked={consentRetention}
                onChange={(e) => setConsentRetention(e.target.checked)}
                className="mt-1 size-4 accent-forest"
              />
              <span>
                I understand my details are kept while my account is active and for up to 3 years after, and I can ask to delete my data anytime.
              </span>
            </label>
          </div>
        )}

        {step === 7 && (
          <div className="space-y-4 text-center">
            <ShieldCheck className="mx-auto size-12 text-forest" />
            <h1 className="font-display text-xl font-bold text-ink">Ready to send?</h1>
            <p className="text-sm text-muted">
              Our team will review your selfie, partner screenshot, and details. It usually takes less than a day.
            </p>
            <Button
              type="button"
              onClick={handleFinalSubmit}
              disabled={saving}
              className="w-full justify-center py-3.5 text-base"
            >
              {saving ? <LoaderCircle className="size-4 animate-spin" /> : null}
              <span>Send my profile for review</span>
            </Button>
          </div>
        )}

        {step < 7 && (
          <div className="mt-8 flex items-center justify-between gap-3">
            {step > 1 ? (
              <button
                type="button"
                onClick={() => setStep((s) => Math.max(1, s - 1))}
                className="inline-flex items-center gap-1.5 rounded-2xl border border-ink/15 px-4 py-3 text-sm font-semibold text-ink hover:bg-cream"
              >
                <ArrowLeft className="size-4" />
                <span>Back</span>
              </button>
            ) : (
              <div />
            )}
            <Button type="button" onClick={saveAndNext} disabled={saving} className="px-6 py-3 text-sm">
              {saving ? <LoaderCircle className="size-4 animate-spin" /> : null}
              <span>Save & continue</span>
              <ArrowRight className="size-4" />
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
