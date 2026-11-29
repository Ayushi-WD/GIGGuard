import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Delivery Partner Onboarding | GIG-Guard",
  description:
    "Complete your gig delivery profile, verify your identity and Aadhaar card, and setup instant disruption income protection.",
};

export default function OnboardingLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
