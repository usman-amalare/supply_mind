"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ArrowUpRight,
  Building2,
  CircleAlert,
  Coins,
  Cpu,
  LayoutDashboard,
  Package,
  RefreshCw,
  ScrollText,
  Users,
} from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { MetricCard } from "@/components/admin/MetricCard";
import { SectionCard, SectionHeader } from "@/components/admin/SectionCard";
import { Badge, workerTone } from "@/components/admin/StatusBadge";
import { Table, TableCard, TD, TH, THead, TR } from "@/components/admin/TableCard";
import { ActivityFeed, HealthIndicator } from "@/components/admin/panels";
import { Donut } from "@/components/admin/charts";
import { Button } from "@/components/admin/controls";
import { InlineError, EmptyState, LoadingBlock } from "@/components/admin/feedback";
import { cx } from "@/lib/cx";
import {
  formatApiErrorMessage,
  getPlatformOverview,
  listPlatformAiUsage,
  listPlatformAuditLogs,
  type PlatformAiUsageRow,
  type PlatformAuditItem,
  type PlatformOverview,
} from "@/lib/api";

function metric(n: number | null): { value: string; unavailable: boolean } {
  return n == null ? { value: "—", unavailable: true } : { value: n.toLocaleString(), unavailable: false };
}

function shortId(id: string | null): string {
  if (!id) return "—";
  return id.length > 12 ? `${id.slice(0, 8)}…` : id;
}

export default function AdminOverviewPage() {
  const [data, setData] = useState<PlatformOverview | null>(null);
  const [usage, setUsage] = useState<PlatformAiUsageRow[]>([]);
  const [audit, setAudit] = useState<PlatformAuditItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const [overview, usageRes, auditRes] = await Promise.allSettled([
      getPlatformOverview(),
      listPlatformAiUsage({ page: 1, page_size: 5 }),
      listPlatformAuditLogs({ page: 1, page_size: 6 }),
    ]);

    if (overview.status === "rejected") {
      setError(formatApiErrorMessage(overview.reason, "Could not load platform overview."));
      setLoading(false);
      return;
    }
    setData(overview.value);
    setUsage(usageRes.status === "fulfilled" ? usageRes.value.items : []);
    setAudit(auditRes.status === "fulfilled" ? auditRes.value.items : []);
    setLoading(false);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (error && !data) {
    return (
      <div className="space-y-6">
        <AdminPageHeader
          icon={LayoutDashboard}
          eyebrow="Platform administration"
          title="Platform overview"
          subtitle="Live aggregates from the platform-admin API."
        />
        <InlineError message={error} onRetry={() => void load()} />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="space-y-6">
        <AdminPageHeader
          icon={LayoutDashboard}
          eyebrow="Platform administration"
          title="Platform overview"
          subtitle="Live aggregates from the platform-admin API."
        />
        <LoadingBlock label="Loading platform overview…" />
      </div>
    );
  }

  const workspaces = metric(data.workspaces_total);
  const users = metric(data.users_total);
  const requests = metric(data.ai_requests);
  const cost = data.ai_estimated_cost == null ? { value: "—", unavailable: true } : { value: data.ai_estimated_cost, unavailable: false };

  const heartbeat = data.worker_heartbeat_status;
  const heartbeatLabel =
    heartbeat === "ok" ? "Operational" : heartbeat === "stale" ? "Degraded" : "Unavailable";

  return (
    <div className="space-y-8">
      <AdminPageHeader
        icon={LayoutDashboard}
        eyebrow="Platform administration"
        title="Platform overview"
        subtitle="Live operational aggregates across every workspace, provider, and background worker."
        actions={
          <Button variant="ghost" icon={<RefreshCw className="h-4 w-4" aria-hidden />} onClick={() => void load()} busy={loading}>
            Refresh
          </Button>
        }
      />

      {error && <InlineError message={error} onRetry={() => void load()} />}

      {/* KPI row — signature language, mixed metrics (not a uniform card wall) */}
      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label="Workspaces"
          value={workspaces.value}
          unavailable={workspaces.unavailable}
          hint={`${data.workspaces_active.toLocaleString()} active · ${data.workspaces_suspended.toLocaleString()} suspended`}
          icon={Building2}
          tone="primary"
          href="/admin/workspaces"
          delay={0}
        />
        <MetricCard
          label="Users"
          value={users.value}
          unavailable={users.unavailable}
          hint={`${data.users_active.toLocaleString()} active · ${data.users_inactive.toLocaleString()} inactive`}
          icon={Users}
          tone="info"
          href="/admin/users"
          delay={60}
        />
        <MetricCard
          label="AI requests (period)"
          value={requests.value}
          unavailable={requests.unavailable}
          hint={data.ai_period_start ? `Since ${data.ai_period_start}` : "Period unavailable"}
          icon={Cpu}
          tone="deep"
          href="/admin/usage"
          delay={120}
        />
        <MetricCard
          label="AI estimated cost"
          value={cost.value}
          unavailable={cost.unavailable}
          hint="Estimated from configured prices — not a billed invoice"
          icon={Coins}
          tone="accent"
          delay={180}
        />
      </div>

      {/* Composition + operational snapshot */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <SectionCard
          className="lg:col-span-3"
          accent
          eyebrow="Composition"
          title="Workspace distribution"
          description="Active versus suspended workspaces across the platform."
          icon={Building2}
        >
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
            <Donut
              segments={[
                { label: "Active", value: data.workspaces_active, color: "#0006B2" },
                { label: "Suspended", value: data.workspaces_suspended, color: "#D2B48C" },
              ]}
              centerValue={String(data.workspaces_total)}
              centerLabel="Workspaces"
            />
            <dl className="grid grid-cols-1 gap-4 self-center">
              <div>
                <dt className="text-[10px] font-bold uppercase tracking-widest text-gray-400">Products tracked</dt>
                <dd className="mt-1 font-mono text-2xl font-bold tabular-nums text-gray-900">
                  {data.products_total == null ? "—" : data.products_total.toLocaleString()}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] font-bold uppercase tracking-widest text-gray-400">Open alerts</dt>
                <dd className="mt-1 font-mono text-2xl font-bold tabular-nums text-gray-900">
                  {data.open_alerts_total == null ? "—" : data.open_alerts_total.toLocaleString()}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] font-bold uppercase tracking-widest text-gray-400">Blocked AI requests</dt>
                <dd className="mt-1 font-mono text-2xl font-bold tabular-nums text-gray-900">
                  {data.ai_blocked_requests == null ? "—" : data.ai_blocked_requests.toLocaleString()}
                </dd>
              </div>
            </dl>
          </div>
        </SectionCard>

        <SectionCard
          className="lg:col-span-2"
          eyebrow="Operations"
          title="System snapshot"
          description="Worker, queue, and alert posture."
          icon={Activity}
          actions={<Link href="/admin/health" className="inline-flex items-center gap-1 text-xs font-bold text-primary hover:underline">Health <ArrowUpRight className="h-3 w-3" aria-hidden /></Link>}
        >
          <div className="space-y-3">
            <HealthIndicator
              icon={Activity}
              label="Worker heartbeat"
              status={heartbeatLabel}
              tone={workerTone(heartbeat)}
              detail={data.worker_last_seen_at ? `Last seen ${data.worker_last_seen_at}` : "No worker has reported"}
            />
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-xl border border-gray-200/70 bg-white/60 px-4 py-3.5">
                <p className="text-[10px] font-bold uppercase tracking-widest text-gray-400">Jobs pending</p>
                <p className="mt-1 font-mono text-xl font-bold tabular-nums text-gray-900">
                  {data.jobs_pending == null ? "—" : data.jobs_pending.toLocaleString()}
                </p>
              </div>
              <div className="rounded-xl border border-gray-200/70 bg-white/60 px-4 py-3.5">
                <p className="text-[10px] font-bold uppercase tracking-widest text-gray-400">Jobs failed</p>
                <p
                  className={cx(
                    "mt-1 font-mono text-xl font-bold tabular-nums",
                    data.jobs_failed ? "text-danger" : "text-gray-900",
                  )}
                >
                  {data.jobs_failed == null ? "—" : data.jobs_failed.toLocaleString()}
                </p>
              </div>
            </div>
            <Link
              href="/admin/jobs"
              className="flex items-center justify-between rounded-xl border border-gray-200/70 bg-white/60 px-4 py-3 text-xs font-bold text-gray-600 transition-colors hover:border-primary/45 hover:text-primary"
            >
              Open background jobs
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden />
            </Link>
          </div>
        </SectionCard>
      </div>

      {/* AI usage table + activity feed */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <SectionHeader
            title="Highest AI usage"
            description="Top workspaces by request volume for the current period."
            actions={<Link href="/admin/usage" className="text-xs font-bold text-primary hover:underline">View all</Link>}
            className="mb-3"
          />
          <TableCard title="Top workspaces" count={usage.length} icon={Cpu}>
            {usage.length === 0 ? (
              <EmptyState
                icon={Cpu}
                title="No AI usage recorded"
                description="No model requests were recorded for the current period."
              />
            ) : (
              <Table minWidth="min-w-[40rem]">
                <THead>
                  <TR>
                    <TH>Workspace</TH>
                    <TH align="right">Requests</TH>
                    <TH align="right">Tokens</TH>
                    <TH align="right">Est. cost</TH>
                    <TH align="right">Blocked</TH>
                  </TR>
                </THead>
                <tbody>
                  {usage.map((row) => (
                    <TR key={row.workspace_id}>
                      <TD className="font-semibold text-gray-800">{row.workspace_name}</TD>
                      <TD align="right" mono>{row.requests.toLocaleString()}</TD>
                      <TD align="right" mono>{(row.prompt_tokens + row.completion_tokens).toLocaleString()}</TD>
                      <TD align="right" mono>{row.estimated_cost ?? "—"}</TD>
                      <TD align="right" mono>{row.blocked_requests.toLocaleString()}</TD>
                    </TR>
                  ))}
                </tbody>
              </Table>
            )}
          </TableCard>
        </div>

        <div className="lg:col-span-2">
          <SectionHeader title="Recent activity" description="Latest platform-wide audit events." className="mb-3" />
          <SectionCard icon={ScrollText} title="Audit trail" bodyClassName="p-3">
            <ActivityFeed
              items={audit.map((item) => ({
                id: item.id,
                icon: CircleAlert,
                tone: item.entity_type === "workspace" ? "primary" : "info",
                title: item.action,
                meta: `${item.entity_type}${item.entity_id ? ` · ${shortId(item.entity_id)}` : ""}${
                  item.actor ? ` · ${item.actor}` : ""
                }`,
                time: item.created_at.slice(5, 16).replace("T", " "),
              }))}
              empty={
                <p className="px-2 py-6 text-center text-sm font-medium text-gray-400">
                  No audit events recorded yet.
                </p>
              }
            />
          </SectionCard>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-gray-200/60 bg-white/60 px-5 py-4 backdrop-blur-lg">
        <p className="text-xs font-medium text-gray-500">
          Snapshot generated at <span className="font-mono font-semibold text-gray-700">{data.generated_at}</span>
        </p>
        <div className="flex items-center gap-2">
          <Badge tone="info">Snapshot</Badge>
          <Badge tone={workerTone(heartbeat)}>
            <Package className="h-3 w-3" aria-hidden />
            Worker {heartbeat}
          </Badge>
        </div>
      </div>
    </div>
  );
}
