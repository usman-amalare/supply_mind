import type { ReactNode } from "react";
import { WorkspaceGate } from "@/components/auth/WorkspaceGate";

export default function WorkspaceLayout({ children }: { children: ReactNode }) {
  return <WorkspaceGate>{children}</WorkspaceGate>;
}
