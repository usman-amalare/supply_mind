import { apiRequest } from "./client";
import type { OnboardingStatus } from "./types";

export async function getOnboardingStatus(): Promise<OnboardingStatus> {
  return apiRequest<OnboardingStatus>("/api/v1/onboarding", { method: "GET", csrf: false });
}

export async function advanceOnboarding(): Promise<OnboardingStatus> {
  return apiRequest<OnboardingStatus>("/api/v1/onboarding/advance", {
    method: "POST",
    csrf: true,
  });
}
