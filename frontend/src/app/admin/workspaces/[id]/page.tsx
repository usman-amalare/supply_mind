"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import {
  Ban,
  Building2,
  ChevronLeft,
  Coins,
  Cpu,
  RotateCcw,
  TriangleAlert,
  Users,
} from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { SectionCard } from "@/components/admin/SectionCard";
import { Badge, workspaceTone } from "@/components/admin/StatusBadge";
import { ActionDialog } from "@/components/admin/Modal";
import { Button } from "@/components/admin/controls";
import { InlineError, LoadingBlock } from "@/components/admin/feedback";
import {
  formatApiErrorMessage,
  getPlatformWorkspace,
  reactivatePlatformWorkspace,
  suspendPlatformWorkspace,
  type PlatformWorkspaceDetail,
} from "@/lib/api";

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-gray-100 py-2.5 last:border-0">
      <dt className="text-[10px] font-bold uppercase tracking-widest text-gray-400">{label}</dt>
      <dd className="text-right text-sm font-semibold text-gray-800">{children}</dd>
    </div>
  );
}

export default function AdminWorkspaceDetailPage() {
  const params = useParams();
  const id = String(params.id ?? "");
  const [data, setData] = useState<PlatformWorkspaceDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState<"suspend" | "reactivate" | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setData(await getPlatformWorkspace(id));
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load workspace."));
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  async function run(kind: "suspend" | "reactivate", reason: string) {
    setBusy(true);
    setActionError(null);
    try {
      const next =
        kind === "suspend"
          ? await suspendPlatformWorkspace(id, reason)
          : await reactivatePlatformWorkspace(id, reason);
      setData(next);
      setAction(null);
    } catch (err) {
      setActionError(formatApiErrorMessage(err, "Action failed."));
    } finally {
      setBusy(false);
    }
  }

  if (error && !data) {
    return (
      <div className="space-y-6">
        <BackLink />
        <InlineError message={error} onRetry={() => void load()} />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="space-y-6">
        <BackLink />
        <LoadingBlock label="Loading workspace…" />
      </div>
    );
  }

  const suspended = Boolean(data.suspended_at);

  return (
    <div className="space-y-6">
      <BackLink />
      <AdminPageHeader
        icon={Building2}
        eyebrow="Workspace"
        title={data.name}
        subtitle={`${data.owner_email ?? "No owner email"} · ${data.currency} · ${data.timezone}`}
        actions={
          suspended ? (
            <Button
              icon={<RotateCcw className="h-4 w-4" aria-hidden />}
              onClick={() => {
                setActionError(null);
                setAction("reactivate");
              }}
            >
              Reactivate
            </Button>
          ) : (
            <Button
              variant="danger"
              icon={<Ban className="h-4 w-4" aria-hidden />}
              onClick={() => {
                setActionError(null);
                setAction("suspend");
              }}
            >
              Suspend
            </Button>
          )
        }
      />

      {error && <InlineError message={error} onRetry={() => void load()} />}

      {suspended && (
        <div className="flex items-start gap-3 rounded-2xl border border-warning/30 bg-warning-soft px-5 py-4">
          <TriangleAlert className="mt-0.5 h-5 w-5 shrink-0 text-warning" aria-hidden />
          <div className="text-sm">
            <p className="font-bold text-warning">Workspace suspended</p>
            <p className="mt-0.5 font-medium text-warning/90">
              {data.suspended_reason ?? "No reason recorded."}
              {data.suspended_at ? ` · ${data.suspended_at}` : ""}
            </p>
            <p className="mt-1 text-xs font-medium text-warning/80">
              Business APIs are blocked server-side while suspended. Platform-admin APIs remain available.
            </p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard icon={Building2} eyebrow="Tenant" title="Identity & settings">
          <dl>
            <Fact label="Name">{data.name}</Fact>
            <Fact label="Industry">{data.industry ?? "Not recorded"}</Fact>
            <Fact label="Size band">{data.size_band ?? "Not recorded"}</Fact>
            <Fact label="Currency">{data.currency}</Fact>
            <Fact label="Timezone">{data.timezone}</Fact>
            <Fact label="Owner">{data.owner_email ?? "Not recorded"}</Fact>
          </dl>
        </SectionCard>

        <SectionCard icon={Building2} eyebrow="Lifecycle" title="Onboarding & status">
          <dl>
            <Fact label="Status">
              <Badge tone={workspaceTone(suspended)}>{suspended ? "Suspended" : "Active"}</Badge>
            </Fact>
            <Fact label="Onboarding step">{data.onboarding_step}</Fact>
            <Fact label="Onboarding completed">
              {data.onboarding_completed_at ?? "Not completed"}
            </Fact>
            <Fact label="Created">{data.created_at}</Fact>
            <Fact label="Suspended at">{data.suspended_at ?? "—"}</Fact>
            <Fact label="Suspended by">{data.suspended_by_user_id ?? "—"}</Fact>
          </dl>
        </SectionCard>

        <SectionCard icon={Users} eyebrow="Membership" title="Access">
          <div className="flex items-end justify-between">
            <div>
              <p className="font-mono text-3xl font-bold tabular-nums text-gray-900">
                {data.member_count.toLocaleString()}
              </p>
              <p className="mt-1 text-[10px] font-bold uppercase tracking-widest text-gray-400">
                Members
              </p>
            </div>
            <Badge tone="info">Tenant-scoped</Badge>
          </div>
        </SectionCard>

        <SectionCard icon={Cpu} eyebrow="Consumption" title="AI usage this period">
          <dl>
            <Fact label="Requests">
              {data.ai_requests == null ? "Unavailable" : data.ai_requests.toLocaleString()}
            </Fact>
            <Fact label="Estimated cost">
              {data.ai_estimated_cost ?? "Unavailable"}
            </Fact>
            <Fact label="Period start">{data.ai_period_start ?? "Unavailable"}</Fact>
          </dl>
          <p className="mt-3 text-xs font-medium text-gray-400">
            Estimated costs use configured token prices and are not billed invoices.
          </p>
        </SectionCard>
      </div>

      <SectionCard icon={Coins} eyebrow="Administration" title="Administrative action">
        <p className="text-sm font-medium text-gray-500">
          Administrative actions are written to the platform audit trail and require a reason.
          Suspension blocks workspace business APIs server-side; platform-admin APIs remain available.
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          {suspended ? (
            <Button
              icon={<RotateCcw className="h-4 w-4" aria-hidden />}
              onClick={() => {
                setActionError(null);
                setAction("reactivate");
              }}
            >
              Reactivate workspace
            </Button>
          ) : (
            <Button
              variant="danger"
              icon={<Ban className="h-4 w-4" aria-hidden />}
              onClick={() => {
                setActionError(null);
                setAction("suspend");
              }}
            >
              Suspend workspace
            </Button>
          )}
        </div>
      </SectionCard>

      <ActionDialog
        open={action !== null}
        title={action === "suspend" ? "Suspend workspace" : "Reactivate workspace"}
        subtitle={data.name}
        icon={action === "suspend" ? Ban : RotateCcw}
        tone={action === "suspend" ? "danger" : "success"}
        confirmLabel={action === "suspend" ? "Suspend workspace" : "Reactivate workspace"}
        warning={
          action === "suspend"
            ? "Suspension immediately blocks this workspace's business APIs for all members."
            : undefined
        }
        description="The reason below is required and recorded in the platform audit trail."
        busy={busy}
        error={actionError}
        onConfirm={(reason) => void run(action ?? "suspend", reason)}
        onClose={() => setAction(null)}
      />
    </div>
  );
}

function BackLink() {
  return (
    <Link
      href="/admin/workspaces"
      className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-widest text-gray-400 transition-colors hover:text-primary"
    >
      <ChevronLeft className="h-3.5 w-3.5" aria-hidden />
      All workspaces
    </Link>
  );
}
