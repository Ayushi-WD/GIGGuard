export const PLATFORMS = ["Swiggy", "Zomato", "Zepto"] as const;
export type Platform = (typeof PLATFORMS)[number];

export const OTHER_PLATFORM_LABEL = "Others";
export type CustomPlatform = string;

export const LOCATION_RISKS = ["low", "medium", "high"] as const;
export type LocationRisk = (typeof LOCATION_RISKS)[number];

/**
 * Risk score the app sends to the pricing API for each zone.
 * Workers only pick their zone; the score is derived for them.
 */
export const LOCATION_RISK_SCORE: Record<LocationRisk, number> = {
  low: 30,
  medium: 55,
  high: 80,
};

export type UserRole = "admin" | "worker";

export interface AuthUser {
  id: string;
  username: string;
  email: string | null;
  role: UserRole;
  worker_id?: string | null;
  full_name?: string;
  worker?: Worker | null;
  token?: string;
}

export interface LoginCredentials {
  username: string;
  password: string;
}

export interface SignUpPayload {
  username: string;
  password: string;
  full_name: string;
  city: string;
  platform: Platform;
  average_daily_income: number;
  experience_days: number;
}

export interface AuthResponse {
  user: {
    id: string;
    username: string;
    role: UserRole;
    worker_id: string | null;
    created_at: string;
  };
  worker: Worker | null;
  token: string;
}

export interface Worker {
  id: string;
  full_name: string;
  city: string;
  platform: Platform;
  average_daily_income: string;
  experience_days: number;
  created_at: string;
}

export interface WorkerCreate {
  full_name: string;
  city: string;
  platform: Platform;
  average_daily_income: number;
  experience_days: number;
}

export interface PricingRequest {
  worker_id: string;
  risk_score: number;
  location_risk: LocationRisk;
  work_days_per_week: number;
}

export interface PricingEstimate {
  worker_id: string;
  weekly_income: string;
  risk_score: string;
  base_premium: string;
  risk_loading: string;
  subtotal: string;
  location_adjustment: string;
  experience_adjustment: string;
  raw_premium: string;
  final_weekly_premium: string;
  calculation_method: "simulated_risk_score";
}

export const LOCATION_RISK_COPY: Record<
  LocationRisk,
  { label: string; short: string; description: string }
> = {
  low: {
    label: "Low risk",
    short: "Low",
    description: "Calmer weather and cleaner air in this zone.",
  },
  medium: {
    label: "Medium risk",
    short: "Medium",
    description: "Occasional disruptions across the work week.",
  },
  high: {
    label: "High risk",
    short: "High",
    description: "Frequent rain, heat or pollution disruptions.",
  },
};

export type BackendPolicyStatus = "active" | "expired" | "cancelled";

export interface PolicyRecord {
  id: string;
  worker_id: string;
  week_start: string;
  week_end: string;
  premium: string | number;
  risk_score: number;
  status: BackendPolicyStatus;
  pricing_method?: string;
}

export type BackendClaimStatus =
  | "pending"
  | "on_hold"
  | "approved"
  | "review"
  | "rejected";

export const CLAIM_STATUS_DISPLAY: Record<BackendClaimStatus, string> = {
  pending: "Checking",
  on_hold: "Waiting for weekly details",
  approved: "Money sent",
  review: "Person checking",
  rejected: "Couldn't pay automatically",
};

export interface BackendClaim {
  id: string;
  policy_id: string;
  event_id: string;
  payout_amount: string;
  status: BackendClaimStatus;
  fraud_score: number | null;
  created_at: string;
}

export interface BackendPayout {
  id: string;
  claim_id: string;
  worker_id: string;
  amount: string;
  paid_at: string;
}

export const DISRUPTION_TYPES = [
  "rain",
  "heat",
  "aqi",
  "flood",
  "curfew",
] as const;

export type DisruptionType = (typeof DISRUPTION_TYPES)[number];

export interface SimulateRequest {
  city: string;
  disruption_type: DisruptionType;
  value: number;
  duration_hours?: number;
}

export interface SimulateResponse {
  triggered: boolean;
  severity_pct: number;
  event_id: string | null;
  claims_created: number;
  total_payout: string | number;
}

export interface RegisterPayload {
  email: string;
  password: string;
  confirm_password?: string;
  full_name?: string;
}

export interface WorkerOnboardingPayload {
  full_name: string;
  contact_number: string;
  marital_status: string;
  email?: string;
  city: string;
  platforms: string[];
  custom_platform?: string;
  min_daily_income: number;
  max_daily_income: number;
  working_hours: number;
  employment_type: string;
  vehicle_type: string;
  aadhaar_number?: string;
  aadhaar_verified: boolean;
  selfie_verified: boolean;
  selfie_data_url?: string;
  platform_id_url?: string;
  nominee_name?: string;
  nominee_relationship?: string;
  nominee_contact?: string;
  nominee_dob?: string;
  payout_upi_id?: string;
}

export interface PolicyQuote {
  worker_id: string;
  city: string;
  platform: string;
  risk_score: number;
  method: string;
  premium: number | string;
  breakdown?: Record<string, unknown>;
}

export interface ClaimReviewItem {
  id: string;
  worker_id: string;
  worker_name: string;
  city: string;
  disruption_type: DisruptionType;
  payout_amount: string | number;
  status: BackendClaimStatus;
  fraud_score: number | null;
  created_at: string;
}

export interface AdminAnalytics {
  total_workers: number;
  active_policies: number;
  total_claims: number;
  approved_claims: number;
  review_claims: number;
  rejected_claims: number;
  total_premiums_collected: string | number;
  total_payouts_disbursed: string | number;
  loss_ratio: number;
  fraud_rate: number;
  city_breakdown: Array<{ city: string; workers: number; claims: number }>;
}

// ---------------------------------------------------------------------------
// V2 Specification Types
// ---------------------------------------------------------------------------

export type ProfileStatus =
  | "account_created"
  | "in_progress"
  | "under_review"
  | "active"
  | "needs_attention"
  | "rejected";

export interface Stage1SignUpPayload {
  full_name?: string;
  email: string;
  password: string;
}

export interface NomineeInput {
  name: string;
  relationship: string;
  phone: string;
  date_of_birth: string;
  share_percentage: number;
}

export interface ProfileStatusResponse {
  profile_status: ProfileStatus;
  activation_step: number;
  next_step_name: string;
  worker_id: string | null;
  full_name: string | null;
  email: string | null;
  status_reason: string | null;
  saved_data: Record<string, unknown>;
  supported_cities: string[];
  phone_verification_required: boolean;
}

export interface V2PriceBreakdown {
  risk_part: string | number;
  earnings_part: string | number;
  hours_part: string | number;
  steady_week_discount: string | number;
  total: string | number;
  checked_income: string | number;
  hours_per_day: string | number;
  clean_weeks_streak: number;
}

export interface V2QuoteResponse {
  worker_id: string;
  risk_score: string | number;
  weekly_premium: string | number;
  pricing_method: string;
  breakdown?: V2PriceBreakdown | null;
}

export type CheckinResult = "looks_good" | "small_note" | "needs_quick_look";

export interface CheckinRecord {
  id: string;
  worker_id: string;
  week_start: string;
  week_end: string;
  days_worked: number;
  lowest_day_earnings: string;
  highest_day_earnings: string;
  total_earned: string;
  average_hours_per_day: number;
  earnings_screenshot_ref: string | null;
  checks_passed: string[];
  notes: string[];
  result: CheckinResult;
  checked_income_used: string;
  review_status: string;
  review_note: string | null;
  created_at: string;
}

export interface CheckinSubmitPayload {
  worker_id: string;
  week_start?: string;
  days_worked: number;
  lowest_day_earnings: number;
  highest_day_earnings: number;
  total_earned?: number;
  average_hours_per_day: number;
  earnings_screenshot_data_url?: string;
}

export interface CheckinSubmitResponse {
  checkin: CheckinRecord;
  checks: Array<{ step: number; label: string; passed: boolean }>;
  result: CheckinResult;
  notes: string[];
  price: V2QuoteResponse;
  released_claims: number;
}

export interface VerificationQueueProfile {
  worker_id: string;
  full_name: string;
  city: string;
  platform: string;
  partner_id: string | null;
  months_on_platform: number | null;
  phone_number: string | null;
  email: string | null;
  date_of_birth: string | null;
  aadhaar_last4: string | null;
  aadhaar_result: string | null;
  selfie_ref: string | null;
  platform_proof_ref: string | null;
  verification_status: ProfileStatus;
  created_at: string;
  is_oldest: boolean;
  overdue_24h: boolean;
  nominees: NomineeInput[];
}

export interface FlaggedCheckinItem {
  checkin_id: string;
  worker_id: string;
  worker_name: string;
  city: string;
  week_start: string;
  week_end: string;
  days_worked: number;
  total_earned: string;
  checked_income_used: string;
  notes: string[];
  review_status: string;
  created_at: string;
}

export interface AdminVerificationsResponse {
  profiles: VerificationQueueProfile[];
  checkins: FlaggedCheckinItem[];
}


