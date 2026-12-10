import { createClient } from "@/lib/supabase";
import type {
  AdminAnalytics,
  AdminVerificationsResponse,
  AuthResponse,
  BackendClaim,
  BackendPayout,
  CheckinRecord,
  CheckinSubmitPayload,
  CheckinSubmitResponse,
  ClaimReviewItem,
  LoginCredentials,
  PolicyQuote,
  PolicyRecord,
  PricingEstimate,
  PricingRequest,
  ProfileStatusResponse,
  RegisterPayload,
  SignUpPayload,
  SimulateRequest,
  SimulateResponse,
  Stage1SignUpPayload,
  V2QuoteResponse,
  Worker,
  WorkerCreate,
  WorkerOnboardingPayload,
} from "@/lib/types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ?? "/api/backend";

export class ApiError extends Error {
  status: number;
  details: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

type RequestOptions = RequestInit & {
  json?: unknown;
};

function extractMessage(body: unknown, status: number): string {
  let messageFromDetail: string | null = null;

  if (typeof body === "string" && body.trim()) {
    messageFromDetail = body;
  } else if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;

    if (typeof detail === "string") {
      messageFromDetail = detail;
    } else if (Array.isArray(detail)) {
      messageFromDetail = detail
        .map((item) => {
          if (item && typeof item === "object" && "msg" in item) {
            const record = item as { loc?: unknown; msg?: unknown };
            const location = Array.isArray(record.loc)
              ? record.loc.filter((part) => part !== "body").join(".")
              : "";
            return `${location ? `${location}: ` : ""}${String(record.msg)}`;
          }
          return String(item);
        })
        .join(" · ");
    }
  }

  // Readable status messages for specific HTTP codes
  switch (status) {
    case 401:
      return (
        messageFromDetail ??
        "Session expired or unauthenticated. Please log in again."
      );
    case 403:
      return (
        messageFromDetail ??
        "Access denied. You do not have permission to view or manage this resource."
      );
    case 409:
      return (
        messageFromDetail ??
        "This worker already has an active policy for this week."
      );
    case 422:
      return (
        messageFromDetail ??
        "Invalid request. Please ensure values are within valid limits (premium must be between ₹49 and ₹99)."
      );
    case 429:
      return (
        messageFromDetail ??
        "Too many requests. Please wait a moment before trying again."
      );
    default:
      return messageFromDetail ?? "Something went wrong. Please try again.";
  }
}

async function request<T>(
  path: string,
  { json, headers, ...options }: RequestOptions = {},
): Promise<T> {
  let response: Response;

  // Retrieve token from Supabase session (single source of truth)
  const supabase = createClient();
  const { data: session } = await supabase.auth.getSession();
  const token = session?.session?.access_token;

  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      cache: "no-store",
      headers: {
        Accept: "application/json",
        ...(json !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...headers,
      },
      body: json !== undefined ? JSON.stringify(json) : options.body,
    });
  } catch (error) {
    if ((error as Error).name === "AbortError") {
      throw error;
    }

    throw new ApiError(
      "Can't reach the GIG-Guard API. Make sure the backend is running on port 8000.",
      0,
    );
  }

  const text = await response.text();
  let body: unknown = null;

  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }

  if (!response.ok) {
    if (response.status === 401) {
      // Sign out from Supabase on 401
      await supabase.auth.signOut();
      if (
        typeof window !== "undefined" &&
        !window.location.pathname.startsWith("/login")
      ) {
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.href = `/login?redirect=${encodeURIComponent(
          window.location.pathname,
        )}`;
      }
    }

    throw new ApiError(extractMessage(body, response.status), response.status, body);
  }

  return body as T;
}

export function getWorkers(signal?: AbortSignal) {
  return request<Worker[]>("/workers", { signal });
}

export function getWorker(workerId: string, signal?: AbortSignal) {
  return request<Worker>(`/workers/${encodeURIComponent(workerId)}`, {
    signal,
  });
}

export function registerWorker(payload: WorkerCreate) {
  return request<Worker>("/workers", { method: "POST", json: payload });
}

export function estimatePremium(payload: PricingRequest) {
  return request<PricingEstimate>("/pricing/estimate", {
    method: "POST",
    json: payload,
  });
}

export function loginUser(payload: LoginCredentials) {
  return request<AuthResponse>("/auth/login", {
    method: "POST",
    json: payload,
  });
}

export function registerUser(payload: RegisterPayload) {
  return request<AuthResponse>("/auth/register", {
    method: "POST",
    json: payload,
  });
}

export function signupUser(payload: SignUpPayload) {
  return request<AuthResponse>("/auth/signup", {
    method: "POST",
    json: payload,
  });
}

export function submitWorkerOnboarding(payload: WorkerOnboardingPayload) {
  return request<AuthResponse>("/workers/onboarding", {
    method: "POST",
    json: payload,
  });
}

export function sendAadhaarOtp(aadhaarNumber: string) {
  return request<{
    success: boolean;
    reference_id: string;
    message: string;
  }>("/kyc/aadhaar/send-otp", {
    method: "POST",
    json: { aadhaar_number: aadhaarNumber },
  });
}

export function verifyAadhaarOtp(referenceId: string, otp: string) {
  return request<{
    verified: boolean;
    name: string;
    masked_aadhaar: string;
    message: string;
  }>("/kyc/aadhaar/verify-otp", {
    method: "POST",
    json: { reference_id: referenceId, otp },
  });
}

export function getPolicyQuote(workerId: string, signal?: AbortSignal) {
  return request<PolicyQuote>(`/pricing/quote/${encodeURIComponent(workerId)}`, {
    signal,
  });
}

export function getClaimsReviewQueue(signal?: AbortSignal) {
  return request<ClaimReviewItem[]>("/claims/review-queue", { signal });
}

export function approveClaim(claimId: string) {
  return request<BackendClaim>(`/claims/${encodeURIComponent(claimId)}/approve`, {
    method: "POST",
  });
}

export function rejectClaim(claimId: string) {
  return request<BackendClaim>(`/claims/${encodeURIComponent(claimId)}/reject`, {
    method: "POST",
  });
}

export function getAdminAnalytics(signal?: AbortSignal) {
  return request<AdminAnalytics>("/admin/analytics", { signal });
}


// ---------------------------------------------------------------------------
// Policies, Claims, Payouts, and Simulation endpoints
// ---------------------------------------------------------------------------

export function activatePolicy(payload: {
  worker_id: string;
  premium: number;
  risk_score: number;
}) {
  return request<PolicyRecord>("/policies", {
    method: "POST",
    json: payload,
  });
}

export function getWorkerPolicies(workerId: string, signal?: AbortSignal) {
  return request<PolicyRecord[]>(
    `/policies/worker/${encodeURIComponent(workerId)}`,
    { signal },
  );
}

export function getWorkerClaims(workerId: string, signal?: AbortSignal) {
  return request<BackendClaim[]>(
    `/claims/worker/${encodeURIComponent(workerId)}`,
    { signal },
  );
}

export function getWorkerPayouts(workerId: string, signal?: AbortSignal) {
  return request<BackendPayout[]>(
    `/payouts/worker/${encodeURIComponent(workerId)}`,
    { signal },
  );
}

export function simulateDisruption(
  payload: SimulateRequest,
  autoApprove = true,
) {
  return request<SimulateResponse>(
    `/simulate/disruption?auto_approve=${autoApprove}`,
    {
      method: "POST",
      json: payload,
    },
  );
}

// ---------------------------------------------------------------------------
// V2 Specification API Functions
// ---------------------------------------------------------------------------

export function signupStage1(payload: Stage1SignUpPayload) {
  return request<AuthResponse>("/auth/signup", {
    method: "POST",
    json: payload,
  });
}

export function getProfileStatus(signal?: AbortSignal) {
  return request<ProfileStatusResponse>("/profile/status", { signal });
}

export function saveActivationStep(
  step: number | string,
  payload: Record<string, unknown>,
) {
  return request<ProfileStatusResponse>(`/profile/activation/${step}`, {
    method: "PUT",
    json: payload,
  });
}

export function sendPhoneOtp(phoneNumber: string) {
  return request<{ sent: boolean; message: string }>(
    "/profile/phone/send",
    {
      method: "POST",
      json: { phone_number: phoneNumber },
    },
  );
}

export function verifyPhoneOtp(phoneNumber: string, code: string) {
  return request<{ verified: boolean; phone_number: string }>(
    "/profile/phone/verify",
    {
      method: "POST",
      json: { phone_number: phoneNumber, code },
    },
  );
}

export function verifyAadhaarV2(aadhaarNumber: string, otp?: string) {
  return request<{
    otp_sent: boolean;
    verified: boolean;
    masked_aadhaar: string;
    aadhaar_last4: string;
    message: string;
  }>("/profile/aadhaar/verify", {
    method: "POST",
    json: otp ? { aadhaar_number: aadhaarNumber, otp } : { aadhaar_number: aadhaarNumber },
  });
}

export function uploadSelfieV2(dataUrl: string) {
  return request<{ uploaded: boolean; selfie_ref: string; quality: Record<string, unknown> }>(
    "/profile/selfie",
    {
      method: "POST",
      json: { data_url: dataUrl },
    },
  );
}

export function uploadPlatformProofV2(dataUrl: string) {
  return request<{ uploaded: boolean; platform_proof_ref: string; quality: Record<string, unknown> }>(
    "/profile/platform-proof",
    {
      method: "POST",
      json: { data_url: dataUrl },
    },
  );
}

export function submitActivationProfile() {
  return request<ProfileStatusResponse>("/profile/submit", {
    method: "POST",
  });
}

export function requestDataDeletion() {
  return request<{ requested: boolean; requested_at: string; message: string }>(
    "/profile/deletion-request",
    {
      method: "POST",
    },
  );
}

export function requestSupportCallback(payload: {
  phone_number?: string;
  screen?: string;
  note?: string;
}) {
  return request<{
    id: string;
    expected_callback_window: string;
    message: string;
  }>("/support/callback", {
    method: "POST",
    json: payload,
  });
}

export function submitWeeklyCheckin(payload: CheckinSubmitPayload) {
  return request<CheckinSubmitResponse>("/checkins", {
    method: "POST",
    json: payload,
  });
}

export function getWorkerCheckins(workerId: string, signal?: AbortSignal) {
  return request<CheckinRecord[]>(
    `/checkins/worker/${encodeURIComponent(workerId)}`,
    { signal },
  );
}

export function getDefaultCheckinWeek(signal?: AbortSignal) {
  return request<{ week_start: string; week_end: string }>(
    "/checkins/default-week",
    { signal },
  );
}

export function getV2Quote(workerId: string, signal?: AbortSignal) {
  return request<V2QuoteResponse>(
    `/pricing/quote/${encodeURIComponent(workerId)}`,
    { signal },
  );
}

export function getAdminVerifications(signal?: AbortSignal) {
  return request<AdminVerificationsResponse>("/admin/verifications", {
    signal,
  });
}

export function decideVerification(
  workerId: string,
  decision: "approve" | "ask_for_change" | "reject",
  reason?: string,
) {
  return request<{
    worker_id: string;
    verification_status: string;
    reason: string | null;
    decided_at: string;
  }>(`/admin/verifications/${encodeURIComponent(workerId)}/decision`, {
    method: "POST",
    json: { decision, reason },
  });
}

export function decideCheckin(
  checkinId: string,
  decision: "approve" | "ask_for_change" | "reject",
  reason?: string,
) {
  return request<{
    checkin_id: string;
    review_status: string;
    reason: string | null;
    decided_at: string;
  }>(`/admin/checkins/${encodeURIComponent(checkinId)}/decision`, {
    method: "POST",
    json: { decision, reason },
  });
}

export function getPrivateFileUrl(ref: string): string {
  return `${API_BASE}/admin/files/${ref}`;
}
