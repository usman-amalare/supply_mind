import { apiRequest } from "./client";
import type {
  WorkspacePatch,
  WorkspaceSettingsPatch,
  WorkspaceSettingsView,
  WorkspaceView,
} from "./types";

/** Authenticated: current session workspace (id from membership, not the client). */
export async function getWorkspace(): Promise<WorkspaceView> {
  return apiRequest<WorkspaceView>("/api/v1/workspace", { method: "GET", csrf: false });
}

export async function updateWorkspace(body: WorkspacePatch): Promise<WorkspaceView> {
  return apiRequest<WorkspaceView>("/api/v1/workspace", {
    method: "PATCH",
    body,
    csrf: true,
  });
}

export async function getWorkspaceSettings(): Promise<WorkspaceSettingsView> {
  return apiRequest<WorkspaceSettingsView>("/api/v1/workspace/settings", {
    method: "GET",
    csrf: false,
  });
}

export async function updateWorkspaceSettings(
  body: WorkspaceSettingsPatch,
): Promise<WorkspaceSettingsView> {
  return apiRequest<WorkspaceSettingsView>("/api/v1/workspace/settings", {
    method: "PATCH",
    body,
    csrf: true,
  });
}

export async function requestRecipientVerification(email: string): Promise<void> {
  await apiRequest("/api/v1/workspace/notification-recipients/verification-requests", {
    method: "POST",
    body: { email },
    csrf: true,
  });
}

export async function confirmRecipientVerification(email: string, token: string): Promise<void> {
  await apiRequest("/api/v1/workspace/notification-recipients/verifications", {
    method: "POST",
    body: { email, token },
    csrf: true,
  });
}
