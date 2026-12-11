"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Ban, ChevronLeft, LogOut, RotateCcw, Shield, UserX, Users } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { SectionCard } from "@/components/admin/SectionCard";
import { Badge, boolTone } from "@/components/admin/StatusBadge";
import { ActionDialog } from "@/components/admin/Modal";
import { Button } from "@/components/admin/controls";
import { EmptyState, InlineError, LoadingBlock } from "@/components/admin/feedback";
import { Table, TD, TH, THead, TR } from "@/components/admin/TableCard";
import {
  formatApiErrorMessage,
  getPlatformUser,
  reactivatePlatformUser,
  revokePlatformUserSessions,
  suspendPlatformUser,
  type PlatformUserDetail,
} from "@/lib/api";

type ActionKind = "suspend" | "reactivate" | "revoke";

const ACTION_META: Record<
  ActionKind,
  { title: string; confirm: string; description: string; warning?: string; tone: "primary" | "danger" | "success" }
> = {
  suspend: {
    title: "Suspend user",
    confirm: "Suspend user",
    description: "The reason below is required and recorded in the platform audit trail.",
    warning: "Suspension blocks this user's access to every workspace they belong to.",
    tone: "danger",
  },
  reactivate: {
    title: "Reactivate user",
    confirm: "Reactivate user",
    description: "The reason below is required and recorded in the platform audit trail.",
    tone: "success",
  },
  revoke: {
    title: "Revoke all sessions",
    confirm: "Revoke sessions",
    description: "The reason below is required and recorded in the platform audit trail.",
    warning: "Every active session for this user will be invalidated immediately.",
    tone: "primary",
  },
};

const ACTION_ICON: Record<ActionKind, typeof Ban> = {
  suspend: Ban,
  reactivate: RotateCcw,
  revoke: LogOut,
};

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-gray-100 py-2.5 last:border-0">
      <dt className="text-[10px] font-bold uppercase tracking-widest text-gray-400">{label}</dt>
      <dd className="text-right text-sm font-semibold text-gray-800">{children}</dd>
    </div>
  );
}

export default function AdminUserDetailPage() {
  const id = String(useParams().id ?? "");
  const [data, setData] = useState<PlatformUserDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [action, setAction] = useState<ActionKind | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setData(await getPlatformUser(id));
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load user."));
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  async function run(kind: ActionKind, reason: string) {
    setBusy(true);
    setActionError(null);
    try {
      const next =
        kind === "suspend"
          ? await suspendPlatformUser(id, reason)
          : kind === "reactivate"
            ? await reactivatePlatformUser(id, reason)
            : await revokePlatformUserSessions(id, reason);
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
        <LoadingBlock label="Loading user…" />
      </div>
    );
  }

  const meta = action ? ACTION_META[action] : null;

  return (
    <div className="space-y-6">
      <BackLink />
      <AdminPageHeader
        icon={Users}
        eyebrow="User"
        title={data.email}
        subtitle={`Created ${data.created_at.slice(0, 10)} · ${data.membership_count} membership${
          data.membership_count === 1 ? "" : "s"
        } · ${data.active_session_count} active session${data.active_session_count === 1 ? "" : "s"}`}
        actions={
          <>
            {data.is_active ? (
              <Button variant="danger" icon={<Ban className="h-4 w-4" aria-hidden />} onClick={() => { setActionError(null); setAction("suspend"); }}>
                Suspend
              </Button>
            ) : (
              <Button icon={<RotateCcw className="h-4 w-4" aria-hidden />} onClick={() => { setActionError(null); setAction("reactivate"); }}>
                Reactivate
              </Button>
            )}
            <Button variant="ghost" icon={<LogOut className="h-4 w-4" aria-hidden />} onClick={() => { setActionError(null); setAction("revoke"); }}>
              Revoke sessions
            </Button>
          </>
        }
      />

      {error && <InlineError message={error} onRetry={() => void load()} />}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard icon={Users} eyebrow="Account" title="Identity">
          <dl>
            <Fact label="Email">{data.email}</Fact>
            <Fact label="Status">
              <Badge tone={data.is_active ? "success" : "neutral"}>
                {data.is_active ? "Active" : "Inactive"}
              </Badge>
            </Fact>
            <Fact label="Platform admin">
              <Badge tone={data.is_platform_admin ? "primary" : "neutral"}>
                {data.is_platform_admin ? (
                  <>
                    <Shield className="h-3 w-3" aria-hidden />
                    Yes
                  </>
                ) : (
                  "No"
                )}
              </Badge>
            </Fact>
            <Fact label="Email verified">
              <Badge tone={boolTone(Boolean(data.email_verified_at))}>
                {data.email_verified_at ? data.email_verified_at.slice(0, 10) : "Unverified"}
              </Badge>
            </Fact>
            <Fact label="Created">{data.created_at}</Fact>
          </dl>
        </SectionCard>

        <SectionCard icon={UserX} eyebrow="Security" title="Sessions">
          <div className="flex items-end justify-between">
            <div>
              <p className="font-mono text-3xl font-bold tabular-nums text-gray-900">
                {data.active_session_count.toLocaleString()}
              </p>
              <p className="mt-1 text-[10px] font-bold uppercase tracking-widest text-gray-400">
                Active sessions
              </p>
            </div>
            <Button
              variant="ghost"
              icon={<LogOut className="h-4 w-4" aria-hidden />}
              onClick={() => { setActionError(null); setAction("revoke"); }}
            >
              Revoke sessions
            </Button>
          </div>
          <p className="mt-4 text-xs font-medium text-gray-400">
            Passwords, tokens, and session identifiers are never displayed.
          </p>
        </SectionCard>
      </div>

      <SectionCard icon={Users} eyebrow="Membership" title="Workspaces" bodyClassName="p-0">
        {data.memberships.length === 0 ? (
          <EmptyState icon={Users} title="No memberships" description="This user does not belong to any workspace." />
        ) : (
          <Table minWidth="min-w-[36rem]">
            <THead>
              <TR>
                <TH>Workspace</TH>
                <TH>Role</TH>
                <TH>Workspace status</TH>
              </TR>
            </THead>
            <tbody>
              {data.memberships.map((m) => (
                <TR key={m.workspace_id}>
                  <TD>
                    <Link
                      href={`/admin/workspaces/${m.workspace_id}`}
                      className="font-semibold text-gray-900 transition-colors hover:text-primary"
                    >
                      {m.workspace_name}
                    </Link>
                  </TD>
                  <TD>
                    <Badge tone="info">{m.role}</Badge>
                  </TD>
                  <TD>
                    <Badge tone={m.workspace_suspended ? "warning" : "success"}>
                      {m.workspace_suspended ? "Suspended" : "Active"}
                    </Badge>
                  </TD>
                </TR>
              ))}
            </tbody>
          </Table>
        )}
      </SectionCard>

      <SectionCard icon={Ban} eyebrow="Administration" title="Administrative actions">
        <p className="text-sm font-medium text-gray-500">
          Administrative actions are written to the platform audit trail and require a reason.
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          {data.is_active ? (
            <Button variant="danger" icon={<Ban className="h-4 w-4" aria-hidden />} onClick={() => { setActionError(null); setAction("suspend"); }}>
              Suspend user
            </Button>
          ) : (
            <Button icon={<RotateCcw className="h-4 w-4" aria-hidden />} onClick={() => { setActionError(null); setAction("reactivate"); }}>
              Reactivate user
            </Button>
          )}
          <Button variant="ghost" icon={<LogOut className="h-4 w-4" aria-hidden />} onClick={() => { setActionError(null); setAction("revoke"); }}>
            Revoke all sessions
          </Button>
        </div>
      </SectionCard>

      <ActionDialog
        open={action !== null}
        title={meta?.title ?? "Administrative action"}
        subtitle={data.email}
        icon={action ? ACTION_ICON[action] : Ban}
        tone={meta?.tone ?? "primary"}
        confirmLabel={meta?.confirm ?? "Confirm"}
        description={meta?.description}
        warning={meta?.warning}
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
      href="/admin/users"
      className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-widest text-gray-400 transition-colors hover:text-primary"
    >
      <ChevronLeft className="h-3.5 w-3.5" aria-hidden />
      All users
    </Link>
  );
}
