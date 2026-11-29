"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  BadgeCheck,
  Building2,
  Camera,
  CheckCircle2,
  Clock,
  HeartHandshake,
  IdCard,
  IndianRupee,
  LoaderCircle,
  Lock,
  Mail,
  MapPin,
  Phone,
  RefreshCw,
  Shield,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Upload,
  User,
  Users,
  Wallet,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  sendAadhaarOtp,
  submitWorkerOnboarding,
  verifyAadhaarOtp,
} from "@/lib/api";
import { cn } from "@/lib/format";
import { getAuthUser, saveAuthUser } from "@/lib/storage";
import { useAuth } from "@/lib/use-auth";

const POPULAR_PLATFORMS = [
  "Swiggy",
  "Zomato",
  "Blinkit",
  "Zepto",
  "Uber",
  "Porter",
  "Amazon Flex",
];

const MAJOR_CITIES = [
  "Mumbai",
  "Delhi",
  "Bengaluru",
  "Chennai",
  "Kolkata",
  "Hyderabad",
  "Pune",
  "Ahmedabad",
  "Jaipur",
  "Lucknow",
];

export default function OnboardingPage() {
  const router = useRouter();
  const { user } = useAuth();

  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Form state
  const [formData, setFormData] = useState({
    // Step 1: Personal Details
    full_name: "",
    contact_number: "",
    marital_status: "single",
    email: "",
    city: "Bengaluru",

    // Step 2: Gig Work Profile
    platforms: ["Swiggy"],
    otherPlatformSelected: false,
    custom_platform: "",
    min_daily_income: "500",
    max_daily_income: "1200",
    working_hours: 8,
    employment_type: "full_time", // full_time | part_time
    vehicle_type: "motorcycle",
    platform_id_file_name: "",

    // Step 3: Identity & KYC
    aadhaar_number: "",
    aadhaar_reference_id: "",
    aadhaar_otp: "",
    aadhaar_verified: false,
    aadhaar_modal_open: false,
    aadhaar_mock_otp: "123456",
    selfie_data_url: "",
    selfie_verified: false,

    // Step 4: Nominee & Payout
    nominee_name: "",
    nominee_relationship: "Spouse",
    nominee_contact: "",
    nominee_dob: "",
    payout_upi_id: "",
  });

  // Camera state for live selfie
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);

  // Prefill email from logged-in session
  useEffect(() => {
    const savedUser = getAuthUser();
    if (savedUser?.username && savedUser.username.includes("@")) {
      setFormData((prev) => ({ ...prev, email: savedUser.username }));
    }
  }, [user]);

  // Turn on camera for selfie step
  useEffect(() => {
    if (step === 3 && !formData.selfie_data_url) {
      startCamera();
    } else {
      stopCamera();
    }
    return () => {
      stopCamera();
    };
  }, [step, formData.selfie_data_url]);

  async function startCamera() {
    setCameraError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
      });
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        videoRef.current.play();
        setCameraActive(true);
      }
    } catch {
      setCameraError("Camera access unavailable. You can click 'Simulate Live Snapshot' below.");
      setCameraActive(false);
    }
  }

  function stopCamera() {
    if (videoRef.current && videoRef.current.srcObject) {
      const stream = videoRef.current.srcObject as MediaStream;
      stream.getTracks().forEach((track) => track.stop());
      videoRef.current.srcObject = null;
      setCameraActive(false);
    }
  }

  function captureSelfie() {
    if (videoRef.current && cameraActive) {
      const video = videoRef.current;
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth || 400;
      canvas.height = video.videoHeight || 300;
      const ctx = canvas.getContext("2d");
      if (ctx) {
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        const dataUrl = canvas.toDataURL("image/jpeg", 0.85);
        setFormData((prev) => ({
          ...prev,
          selfie_data_url: dataUrl,
          selfie_verified: true,
        }));
        stopCamera();
        return;
      }
    }

    // Fallback simulation
    simulateSelfieSnapshot();
  }

  function simulateSelfieSnapshot() {
    // Generate a placeholder verification avatar canvas
    const canvas = document.createElement("canvas");
    canvas.width = 300;
    canvas.height = 300;
    const ctx = canvas.getContext("2d");
    if (ctx) {
      ctx.fillStyle = "#0c3b2e";
      ctx.fillRect(0, 0, 300, 300);
      ctx.fillStyle = "#ffba08";
      ctx.font = "bold 20px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("LIVE VERIFIED", 150, 140);
      ctx.fillStyle = "#ffffff";
      ctx.font = "14px sans-serif";
      ctx.fillText(formData.full_name || "GIG Worker", 150, 175);
    }
    const dataUrl = canvas.toDataURL("image/png");
    setFormData((prev) => ({
      ...prev,
      selfie_data_url: dataUrl,
      selfie_verified: true,
    }));
    stopCamera();
  }

  function togglePlatform(platform: string) {
    setFormData((prev) => {
      const current = prev.platforms;
      if (current.includes(platform)) {
        if (current.length === 1 && !prev.otherPlatformSelected) return prev;
        return { ...prev, platforms: current.filter((p) => p !== platform) };
      } else {
        return { ...prev, platforms: [...current, platform] };
      }
    });
  }

  async function handleAadhaarSendOtp() {
    const rawNumber = formData.aadhaar_number.replace(/\s+/g, "");
    if (rawNumber.length !== 12 || !/^\d+$/.test(rawNumber)) {
      setError("Please enter a valid 12-digit Aadhaar number.");
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const res = await sendAadhaarOtp(rawNumber);
      setFormData((prev) => ({
        ...prev,
        aadhaar_reference_id: res.reference_id,
        aadhaar_mock_otp: res.mock_otp,
        aadhaar_modal_open: true,
      }));
    } catch (e: any) {
      setError(e.message || "Failed to send Aadhaar verification OTP.");
    } finally {
      setLoading(false);
    }
  }

  async function handleAadhaarVerifyOtp() {
    if (!formData.aadhaar_otp || formData.aadhaar_otp.length < 4) {
      setError("Please enter the 6-digit OTP.");
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const res = await verifyAadhaarOtp(
        formData.aadhaar_reference_id,
        formData.aadhaar_otp,
      );
      if (res.verified) {
        setFormData((prev) => ({
          ...prev,
          aadhaar_verified: true,
          aadhaar_modal_open: false,
        }));
      }
    } catch (e: any) {
      setError(e.message || "Invalid OTP entered.");
    } finally {
      setLoading(false);
    }
  }

  function validateStep(currentStep: number): boolean {
    setError(null);
    if (currentStep === 1) {
      if (!formData.full_name.trim()) {
        setError("Please enter your full legal name.");
        return false;
      }
      if (!formData.contact_number.trim() || formData.contact_number.length < 10) {
        setError("Please enter a valid 10-digit mobile number.");
        return false;
      }
      if (!formData.city.trim()) {
        setError("Please select or enter your working city.");
        return false;
      }
      return true;
    }

    if (currentStep === 2) {
      if (
        formData.platforms.length === 0 &&
        (!formData.otherPlatformSelected || !formData.custom_platform.trim())
      ) {
        setError("Please select at least one delivery platform or enter a custom one.");
        return false;
      }
      const minInc = Number(formData.min_daily_income);
      const maxInc = Number(formData.max_daily_income);
      if (minInc <= 0 || maxInc <= 0 || maxInc < minInc) {
        setError("Please enter valid minimum and maximum daily earnings (Max must be >= Min).");
        return false;
      }
      return true;
    }

    if (currentStep === 3) {
      if (!formData.aadhaar_verified) {
        setError("Please verify your Aadhaar number to complete KYC.");
        return false;
      }
      if (!formData.selfie_verified) {
        setError("Please take a real-time selfie verification photo.");
        return false;
      }
      return true;
    }

    return true;
  }

  async function handleFinalSubmit() {
    if (!validateStep(4)) return;

    if (!formData.nominee_name.trim()) {
      setError("Please enter the nominee's full name.");
      return;
    }
    if (!formData.payout_upi_id.trim()) {
      setError("Please enter your UPI ID or Bank account for instant claims payout.");
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const activePlatforms = [...formData.platforms];
      if (formData.otherPlatformSelected && formData.custom_platform.trim()) {
        activePlatforms.push(formData.custom_platform.trim());
      }

      const res = await submitWorkerOnboarding({
        full_name: formData.full_name.trim(),
        contact_number: formData.contact_number.trim(),
        marital_status: formData.marital_status,
        email: formData.email.trim() || undefined,
        city: formData.city.trim(),
        platforms: activePlatforms,
        custom_platform: formData.custom_platform.trim() || undefined,
        min_daily_income: Number(formData.min_daily_income),
        max_daily_income: Number(formData.max_daily_income),
        working_hours: Number(formData.working_hours),
        employment_type: formData.employment_type,
        vehicle_type: formData.vehicle_type,
        aadhaar_number: formData.aadhaar_number.replace(/\s+/g, ""),
        aadhaar_verified: formData.aadhaar_verified,
        selfie_verified: formData.selfie_verified,
        selfie_data_url: formData.selfie_data_url || undefined,
        platform_id_url: formData.platform_id_file_name || undefined,
        nominee_name: formData.nominee_name.trim(),
        nominee_relationship: formData.nominee_relationship,
        nominee_contact: formData.nominee_contact.trim() || undefined,
        nominee_dob: formData.nominee_dob || undefined,
        payout_upi_id: formData.payout_upi_id.trim(),
      });

      // Update auth store with newly linked worker
      const authUser = getAuthUser();
      if (authUser && res.worker) {
        saveAuthUser({
          ...authUser,
          worker_id: res.worker.id,
          full_name: res.worker.full_name,
          worker: res.worker,
        });
      }

      router.push(`/dashboard/${res.worker?.id ?? ""}?onboarded=true`);
    } catch (e: any) {
      setError(e.message || "Failed to complete onboarding. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  const avgIncome = Math.round(
    (Number(formData.min_daily_income || 0) + Number(formData.max_daily_income || 0)) / 2,
  );

  return (
    <div className="min-h-screen bg-cream/30 py-10 px-4 sm:px-6">
      <div className="mx-auto max-w-3xl">
        {/* Progress Stepper Header */}
        <div className="mb-8">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-forest">
              Delivery Partner Onboarding
            </span>
            <span className="text-xs font-medium text-muted">
              Step {step} of 4
            </span>
          </div>

          <div className="mt-3 grid grid-cols-4 gap-2">
            {[
              { num: 1, label: "Personal" },
              { num: 2, label: "Gig Work" },
              { num: 3, label: "KYC & Selfie" },
              { num: 4, label: "Nominee & Payout" },
            ].map((s) => (
              <div key={s.num} className="space-y-1">
                <div
                  className={cn(
                    "h-2 w-full rounded-full transition-all duration-300",
                    step > s.num
                      ? "bg-forest"
                      : step === s.num
                        ? "bg-forest/80"
                        : "bg-ink/10",
                  )}
                />
                <span className="block text-[11px] font-medium text-muted">
                  {s.label}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Error Notification */}
        {error && (
          <div className="mb-6 rounded-2xl border border-danger/20 bg-danger/10 p-4 text-xs font-medium text-danger">
            {error}
          </div>
        )}

        {/* Step Card Container */}
        <div className="rounded-3xl border border-ink/10 bg-paper p-6 shadow-soft sm:p-8">
          {/* STEP 1: PERSONAL DETAILS */}
          {step === 1 && (
            <div className="space-y-6">
              <div>
                <h2 className="font-serif text-2xl font-bold text-ink">
                  Personal Details
                </h2>
                <p className="mt-1 text-xs text-muted">
                  Let&apos;s start with your basic contact and demographic information.
                </p>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Full Legal Name (as per Aadhaar)
                  </label>
                  <div className="relative mt-2">
                    <User className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted" />
                    <input
                      type="text"
                      required
                      placeholder="e.g. Ramesh Kumar"
                      value={formData.full_name}
                      onChange={(e) =>
                        setFormData({ ...formData, full_name: e.target.value })
                      }
                      className="w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 pl-11 pr-4 text-sm font-medium text-ink outline-none transition focus:border-forest focus:bg-paper"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Contact Number (WhatsApp enabled)
                  </label>
                  <div className="relative mt-2">
                    <Phone className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted" />
                    <input
                      type="tel"
                      required
                      placeholder="9876543210"
                      maxLength={10}
                      value={formData.contact_number}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          contact_number: e.target.value.replace(/\D/g, ""),
                        })
                      }
                      className="w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 pl-11 pr-4 text-sm font-medium text-ink outline-none transition focus:border-forest focus:bg-paper"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Marital Status
                  </label>
                  <select
                    value={formData.marital_status}
                    onChange={(e) =>
                      setFormData({ ...formData, marital_status: e.target.value })
                    }
                    className="mt-2 w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 px-4 text-sm font-medium text-ink outline-none transition focus:border-forest focus:bg-paper"
                  >
                    <option value="single">Single</option>
                    <option value="married">Married</option>
                    <option value="other">Other</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Email Address
                  </label>
                  <div className="relative mt-2">
                    <Mail className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted" />
                    <input
                      type="email"
                      placeholder="rider@example.com"
                      value={formData.email}
                      onChange={(e) =>
                        setFormData({ ...formData, email: e.target.value })
                      }
                      className="w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 pl-11 pr-4 text-sm font-medium text-ink outline-none transition focus:border-forest focus:bg-paper"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Primary Operating City
                  </label>
                  <div className="relative mt-2">
                    <MapPin className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted" />
                    <select
                      value={formData.city}
                      onChange={(e) =>
                        setFormData({ ...formData, city: e.target.value })
                      }
                      className="w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 pl-11 pr-4 text-sm font-medium text-ink outline-none transition focus:border-forest focus:bg-paper"
                    >
                      {MAJOR_CITIES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* STEP 2: GIG WORK PROFILE */}
          {step === 2 && (
            <div className="space-y-6">
              <div>
                <h2 className="font-serif text-2xl font-bold text-ink">
                  Gig Delivery Profile
                </h2>
                <p className="mt-1 text-xs text-muted">
                  Select the platforms you deliver for and your daily schedule. This informs our AI parametric risk pricing.
                </p>
              </div>

              {/* Delivery Platforms multi-select */}
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-muted mb-2">
                  Platforms You Work On (Select all that apply)
                </label>
                <div className="flex flex-wrap gap-2">
                  {POPULAR_PLATFORMS.map((plat) => {
                    const isSelected = formData.platforms.includes(plat);
                    return (
                      <button
                        key={plat}
                        type="button"
                        onClick={() => togglePlatform(plat)}
                        className={cn(
                          "rounded-full border px-4 py-2 text-xs font-semibold transition",
                          isSelected
                            ? "border-forest bg-forest text-paper"
                            : "border-ink/15 bg-cream/30 text-ink hover:border-forest/50",
                        )}
                      >
                        {isSelected && <BadgeCheck className="inline-block size-3.5 mr-1" />}
                        {plat}
                      </button>
                    );
                  })}

                  {/* "Others" Option */}
                  <button
                    type="button"
                    onClick={() =>
                      setFormData((prev) => ({
                        ...prev,
                        otherPlatformSelected: !prev.otherPlatformSelected,
                      }))
                    }
                    className={cn(
                      "rounded-full border px-4 py-2 text-xs font-semibold transition",
                      formData.otherPlatformSelected
                        ? "border-forest bg-forest text-paper"
                        : "border-ink/15 bg-cream/30 text-ink hover:border-forest/50",
                    )}
                  >
                    + Others
                  </button>
                </div>

                {/* Dynamic box for custom platform */}
                {formData.otherPlatformSelected && (
                  <div className="mt-3">
                    <input
                      type="text"
                      placeholder="Enter other delivery app name (e.g. Shadowfax, Dunzo, BigBasket)"
                      value={formData.custom_platform}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          custom_platform: e.target.value,
                        })
                      }
                      className="w-full rounded-2xl border border-forest/30 bg-paper py-2.5 px-4 text-xs font-medium text-ink outline-none ring-2 ring-forest/10"
                    />
                  </div>
                )}
              </div>

              {/* Income Range */}
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Minimum Daily Income (₹)
                  </label>
                  <div className="relative mt-2">
                    <IndianRupee className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted" />
                    <input
                      type="number"
                      min={100}
                      value={formData.min_daily_income}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          min_daily_income: e.target.value,
                        })
                      }
                      className="w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 pl-11 pr-4 text-sm font-medium text-ink outline-none transition focus:border-forest focus:bg-paper"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Maximum Daily Income (₹)
                  </label>
                  <div className="relative mt-2">
                    <IndianRupee className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted" />
                    <input
                      type="number"
                      min={100}
                      value={formData.max_daily_income}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          max_daily_income: e.target.value,
                        })
                      }
                      className="w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 pl-11 pr-4 text-sm font-medium text-ink outline-none transition focus:border-forest focus:bg-paper"
                    />
                  </div>
                </div>
              </div>

              <div className="rounded-2xl border border-forest/15 bg-forest/5 p-3 text-xs text-forest">
                Estimated Average Daily Income: <strong>₹{avgIncome}</strong>. (Your weather disruption payout will protect up to 100% of this amount).
              </div>

              {/* Working Hours & Employment Type */}
              <div className="grid gap-4 sm:grid-cols-3">
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Daily Working Hours
                  </label>
                  <div className="relative mt-2">
                    <Clock className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted" />
                    <input
                      type="number"
                      min={1}
                      max={18}
                      value={formData.working_hours}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          working_hours: Number(e.target.value),
                        })
                      }
                      className="w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 pl-11 pr-4 text-sm font-medium text-ink outline-none transition focus:border-forest focus:bg-paper"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Shift Commitment
                  </label>
                  <select
                    value={formData.employment_type}
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        employment_type: e.target.value,
                      })
                    }
                    className="mt-2 w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 px-4 text-sm font-medium text-ink outline-none transition focus:border-forest focus:bg-paper"
                  >
                    <option value="full_time">Full Time</option>
                    <option value="part_time">Part Time</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Vehicle Type
                  </label>
                  <select
                    value={formData.vehicle_type}
                    onChange={(e) =>
                      setFormData({
                        ...formData,
                        vehicle_type: e.target.value,
                      })
                    }
                    className="mt-2 w-full rounded-2xl border border-ink/15 bg-cream/40 py-3 px-4 text-sm font-medium text-ink outline-none transition focus:border-forest focus:bg-paper"
                  >
                    <option value="motorcycle">Petrol Bike / Scooter</option>
                    <option value="ev_scooter">Electric Scooter (EV)</option>
                    <option value="bicycle">Bicycle</option>
                    <option value="walking">Walker</option>
                  </select>
                </div>
              </div>

              {/* Platform Profile ID Picture Upload */}
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                  Platform Profile Screenshot / ID Card (Optional)
                </label>
                <div className="mt-2 flex items-center gap-3">
                  <label className="cursor-pointer inline-flex items-center gap-2 rounded-2xl border border-dashed border-ink/25 bg-cream/20 px-4 py-3 text-xs font-medium text-ink hover:bg-cream/40">
                    <Upload className="size-4 text-forest" />
                    <span>Upload Partner ID Screenshot</span>
                    <input
                      type="file"
                      accept="image/*"
                      className="hidden"
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (file) {
                          setFormData({
                            ...formData,
                            platform_id_file_name: file.name,
                          });
                        }
                      }}
                    />
                  </label>
                  {formData.platform_id_file_name && (
                    <span className="text-xs text-forest font-semibold flex items-center gap-1">
                      <CheckCircle2 className="size-3.5" />
                      {formData.platform_id_file_name}
                    </span>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* STEP 3: IDENTITY & KYC VERIFICATION */}
          {step === 3 && (
            <div className="space-y-6">
              <div>
                <h2 className="font-serif text-2xl font-bold text-ink">
                  Identity & Live Verification
                </h2>
                <p className="mt-1 text-xs text-muted">
                  Verify your Aadhaar card and take a real-time verification selfie.
                </p>
              </div>

              {/* Aadhaar Verification Box */}
              <div className="rounded-2xl border border-ink/15 bg-cream/20 p-5">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <IdCard className="size-5 text-forest" />
                    <span className="text-sm font-bold text-ink">
                      Aadhaar Card Verification
                    </span>
                  </div>
                  {formData.aadhaar_verified ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-forest/10 px-3 py-1 text-xs font-bold text-forest">
                      <CheckCircle2 className="size-3.5" />
                      Aadhaar Verified
                    </span>
                  ) : (
                    <span className="text-xs text-muted">Govt UIDAI Verified</span>
                  )}
                </div>

                {!formData.aadhaar_verified ? (
                  <div className="mt-4 flex flex-col sm:flex-row gap-3">
                    <input
                      type="text"
                      placeholder="Enter 12-digit Aadhaar Number"
                      maxLength={14}
                      value={formData.aadhaar_number}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          aadhaar_number: e.target.value.replace(/\D/g, ""),
                        })
                      }
                      className="flex-1 rounded-2xl border border-ink/15 bg-paper py-3 px-4 text-sm font-medium text-ink outline-none transition focus:border-forest"
                    />
                    <Button
                      type="button"
                      disabled={loading || formData.aadhaar_number.length !== 12}
                      onClick={handleAadhaarSendOtp}
                      className="justify-center whitespace-nowrap text-xs"
                    >
                      {loading ? (
                        <LoaderCircle className="size-4 animate-spin" />
                      ) : (
                        "Verify via DigiLocker OTP"
                      )}
                    </Button>
                  </div>
                ) : (
                  <p className="mt-2 text-xs text-forest">
                    Identity verified for Aadhaar ending in{" "}
                    <strong>XXXX-XXXX-{formData.aadhaar_number.slice(-4)}</strong>.
                  </p>
                )}

                {/* Aadhaar OTP Modal */}
                {formData.aadhaar_modal_open && (
                  <div className="mt-4 rounded-2xl border border-forest/30 bg-paper p-4 shadow-sm">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-ink">
                        Enter 6-Digit Verification Code
                      </span>
                      <span className="text-[11px] font-semibold text-forest bg-forest/10 px-2 py-0.5 rounded">
                        Mock Demo OTP: {formData.aadhaar_mock_otp}
                      </span>
                    </div>
                    <div className="mt-3 flex gap-2">
                      <input
                        type="text"
                        maxLength={6}
                        placeholder="123456"
                        value={formData.aadhaar_otp}
                        onChange={(e) =>
                          setFormData({
                            ...formData,
                            aadhaar_otp: e.target.value.replace(/\D/g, ""),
                          })
                        }
                        className="w-36 text-center tracking-widest font-mono text-base font-bold rounded-xl border border-ink/20 py-2"
                      />
                      <Button
                        type="button"
                        disabled={loading}
                        onClick={handleAadhaarVerifyOtp}
                        className="text-xs"
                      >
                        Confirm OTP
                      </Button>
                    </div>
                  </div>
                )}
              </div>

              {/* Real-time Selfie Verification */}
              <div className="rounded-2xl border border-ink/15 bg-cream/20 p-5">
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <Camera className="size-5 text-forest" />
                    <span className="text-sm font-bold text-ink">
                      Real-Time Selfie Verification
                    </span>
                  </div>
                  {formData.selfie_verified && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-forest/10 px-3 py-1 text-xs font-bold text-forest">
                      <CheckCircle2 className="size-3.5" />
                      Face Verified
                    </span>
                  )}
                </div>

                {!formData.selfie_data_url ? (
                  <div className="space-y-4">
                    <div className="relative mx-auto aspect-video max-w-sm overflow-hidden rounded-2xl border border-ink/15 bg-ink/5">
                      <video
                        ref={videoRef}
                        playsInline
                        muted
                        className="h-full w-full object-cover"
                      />
                      {/* Face positioning oval overlay */}
                      <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                        <div className="h-44 w-36 rounded-full border-2 border-dashed border-forest/60 bg-forest/5" />
                      </div>
                    </div>

                    {cameraError && (
                      <p className="text-center text-xs text-muted">
                        {cameraError}
                      </p>
                    )}

                    <div className="flex flex-col sm:flex-row justify-center gap-3">
                      <Button
                        type="button"
                        onClick={captureSelfie}
                        className="justify-center text-xs"
                      >
                        <Camera className="size-4 mr-1" />
                        Capture Live Selfie
                      </Button>
                      <button
                        type="button"
                        onClick={simulateSelfieSnapshot}
                        className="rounded-2xl border border-ink/15 px-4 py-2.5 text-xs font-semibold text-ink hover:bg-cream/40"
                      >
                        Simulate Instant Snapshot
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-center gap-4">
                    <img
                      src={formData.selfie_data_url}
                      alt="Verified Selfie"
                      className="size-24 rounded-2xl object-cover border border-forest/30 shadow-sm"
                    />
                    <div className="space-y-2">
                      <p className="text-xs font-medium text-forest flex items-center gap-1.5">
                        <CheckCircle2 className="size-4" />
                        Liveness check verified successfully!
                      </p>
                      <button
                        type="button"
                        onClick={() =>
                          setFormData({
                            ...formData,
                            selfie_data_url: "",
                            selfie_verified: false,
                          })
                        }
                        className="inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-ink"
                      >
                        <RefreshCw className="size-3" />
                        Retake Photo
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* STEP 4: NOMINEE & PAYOUT SETUP */}
          {step === 4 && (
            <div className="space-y-6">
              <div>
                <h2 className="font-serif text-2xl font-bold text-ink">
                  Nominee & Payout Details
                </h2>
                <p className="mt-1 text-xs text-muted">
                  Specify who will receive policy benefits in unforeseen emergencies, and provide your UPI ID for instant weather disruption payouts.
                </p>
              </div>

              {/* Nominee Details Section */}
              <div className="rounded-2xl border border-ink/15 bg-cream/20 p-5 space-y-4">
                <div className="flex items-center gap-2">
                  <HeartHandshake className="size-5 text-forest" />
                  <span className="text-sm font-bold text-ink">
                    Nominee Details
                  </span>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                      Nominee Full Legal Name
                    </label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Sunita Devi"
                      value={formData.nominee_name}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          nominee_name: e.target.value,
                        })
                      }
                      className="mt-2 w-full rounded-2xl border border-ink/15 bg-paper py-3 px-4 text-sm font-medium text-ink outline-none transition focus:border-forest"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                      Relationship
                    </label>
                    <select
                      value={formData.nominee_relationship}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          nominee_relationship: e.target.value,
                        })
                      }
                      className="mt-2 w-full rounded-2xl border border-ink/15 bg-paper py-3 px-4 text-sm font-medium text-ink outline-none transition focus:border-forest"
                    >
                      <option value="Spouse">Spouse</option>
                      <option value="Parent">Parent (Mother / Father)</option>
                      <option value="Child">Child</option>
                      <option value="Sibling">Brother / Sister</option>
                      <option value="Other">Other Trusted Relative</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                      Nominee Contact Number
                    </label>
                    <input
                      type="tel"
                      maxLength={10}
                      placeholder="9876543210"
                      value={formData.nominee_contact}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          nominee_contact: e.target.value.replace(/\D/g, ""),
                        })
                      }
                      className="mt-2 w-full rounded-2xl border border-ink/15 bg-paper py-3 px-4 text-sm font-medium text-ink outline-none transition focus:border-forest"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                      Nominee Date of Birth / Age
                    </label>
                    <input
                      type="date"
                      value={formData.nominee_dob}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          nominee_dob: e.target.value,
                        })
                      }
                      className="mt-2 w-full rounded-2xl border border-ink/15 bg-paper py-3 px-4 text-sm font-medium text-ink outline-none transition focus:border-forest"
                    />
                  </div>
                </div>
              </div>

              {/* Instant Claim Payout Setup */}
              <div className="rounded-2xl border border-forest/20 bg-forest/5 p-5">
                <div className="flex items-center gap-2">
                  <Wallet className="size-5 text-forest" />
                  <span className="text-sm font-bold text-forest">
                    Instant Disruption Payout Setup
                  </span>
                </div>
                <p className="mt-1 text-xs text-muted">
                  When weather disruptions (heavy rain, heatwave) hit your city, your micro-insurance payout lands directly here.
                </p>

                <div className="mt-4">
                  <label className="block text-xs font-semibold uppercase tracking-wider text-muted">
                    Worker UPI ID (e.g. GooglePay, PhonePe, Paytm, BHIM)
                  </label>
                  <div className="relative mt-2">
                    <Smartphone className="absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted" />
                    <input
                      type="text"
                      required
                      placeholder="username@okhdfcbank or 9876543210@paytm"
                      value={formData.payout_upi_id}
                      onChange={(e) =>
                        setFormData({
                          ...formData,
                          payout_upi_id: e.target.value,
                        })
                      }
                      className="w-full rounded-2xl border border-ink/15 bg-paper py-3 pl-11 pr-4 text-sm font-medium text-ink outline-none transition focus:border-forest"
                    />
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Stepper Navigation Buttons */}
          <div className="mt-8 flex items-center justify-between border-t border-ink/10 pt-6">
            {step > 1 ? (
              <button
                type="button"
                onClick={() => setStep(step - 1)}
                className="inline-flex items-center gap-2 rounded-2xl border border-ink/15 bg-paper px-5 py-2.5 text-xs font-semibold text-ink hover:bg-cream/40"
              >
                <ArrowLeft className="size-4" />
                <span>Back</span>
              </button>
            ) : (
              <div />
            )}

            {step < 4 ? (
              <Button
                type="button"
                onClick={() => {
                  if (validateStep(step)) {
                    setStep(step + 1);
                  }
                }}
                className="justify-center text-xs"
              >
                <span>Continue to Step {step + 1}</span>
                <ArrowRight className="size-4" />
              </Button>
            ) : (
              <Button
                type="button"
                disabled={loading}
                onClick={handleFinalSubmit}
                className="justify-center text-xs"
              >
                {loading ? (
                  <>
                    <LoaderCircle className="size-4 animate-spin" />
                    <span>Activating GIGGuard Protection...</span>
                  </>
                ) : (
                  <>
                    <span>Complete Onboarding & View Quote</span>
                    <Sparkles className="size-4" />
                  </>
                )}
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
