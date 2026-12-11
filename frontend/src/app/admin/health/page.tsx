"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Bot,
  Database,
  Gauge,
  HardDrive,
  Mail,
  RefreshCw,
  Server,
  ShieldCheck,
  Wrench,
} from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { SectionCard } from "@/components/admin/SectionCard";
import { Badge, StatusDot, workerTone } from "@/components/admin/StatusBadge";
import { HealthIndicator } from "@/components/admin/panels";
import { Button } from "@/components/admin/controls";
import { InlineError, LoadingBlock, UnavailableNotice } from "@/components/admin/feedback";
import { formatApiErrorMessage, getPlatformHealth, type PlatformHealth } from "@/lib/api";

export default function AdminHealthPage() {
  const [data, setData] = useState<PlatformHealth | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await getPlatformHealth());
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load system health."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const header = (
    <AdminPageHeader
      icon={Gauge}
      eyebrow="Monitoring"
      title="System health"
      subtitle="Reachability of the API, database, worker, and configured integrations."
      actions={
        <Button variant="ghost" icon={<RefreshCw className="h-4 w-4" aria-hidden />} onClick={() => void load()} busy={loading}>
          Refresh
        </Button>
      }
    />
  );

  if (error && !data) {
    return (
      <div className="space-y-6">
        {header}
        <InlineError message={error} onRetry={() => void load()} />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="space-y-6">
        {header}
        <LoadingBlock label="Loading system health…" />
      </div>
    );
  }

  const heartbeat = data.worker_heartbeat_status;
  const heartbeatLabel =
    heartbeat === "ok" ? "Operational" : heartbeat === "stale" ? "Degraded" : "Unavailable";
  const dbOk = data.database === "ok";

  const smtpStatus = !data.smtp_configured
    ? { label: "Not configured", tone: "neutral" as const }
    : data.smtp_enabled
      ? { label: "Configured", tone: "info" as const }
      : { label: "Configured · disabled", tone: "warning" as const };

  const aiStatus = data.ai_live_configured
    ? { label: "Live configured", tone: "success" as const }
    : { label: "Not configured", tone: "neutral" as const };

  return (
    <div className="space-y-8">
      {header}

      {error && <InlineError message={error} onRetry={() => void load()} />}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <SectionCard
          className="lg:col-span-3"
          accent
          eyebrow="Core services"
          title="Reachability"
          description="Live checks performed while serving this request."
          icon={Server}
        >
          <div className="space-y-3">
            <HealthIndicator
              icon={Server}
              label="Platform API"
              status="Operational"
              tone="success"
              detail="Responding to this request"
            />
            <HealthIndicator
              icon={Database}
              label="Database"
              status={dbOk ? "Operational" : "Unavailable"}
              tone={dbOk ? "success" : "danger"}
              detail={dbOk ? "Connectivity check passed" : "Connectivity check failed"}
            />
            <HealthIndicator
              icon={Server}
              label="Background worker"
              status={heartbeatLabel}
              tone={workerTone(heartbeat)}
              detail={data.worker_last_seen_at ? `Last seen ${data.worker_last_seen_at}` : "No worker has reported yet"}
            />
          </div>
        </SectionCard>

        <SectionCard
          className="lg:col-span-2"
          eyebrow="Integrations"
          title="Configured providers"
          description="Configuration status only."
          icon={Wrench}
        >
          <dl className="space-y-3">
            <div className="flex items-center justify-between gap-3 rounded-xl border border-gray-200/70 bg-white/60 px-4 py-3.5">
              <dt className="flex items-center gap-3">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-info-soft text-info">
                  <Mail className="h-4 w-4" aria-hidden />
                </span>
                <span className="text-sm font-bold text-gray-800">Email (SMTP)</span>
              </dt>
              <dd>
                <Badge tone={smtpStatus.tone}>
                  <StatusDot tone={smtpStatus.tone} />
                  {smtpStatus.label}
                </Badge>
              </dd>
            </div>

            <div className="flex items-center justify-between gap-3 rounded-xl border border-gray-200/70 bg-white/60 px-4 py-3.5">
              <dt className="flex items-center gap-3">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary/10 text-primary">
                  <Bot className="h-4 w-4" aria-hidden />
                </span>
                <span className="text-sm font-bold text-gray-800">
                  AI provider <span className="font-mono text-xs font-semibold text-gray-500">{data.ai_provider}</span>
                </span>
              </dt>
              <dd>
                <Badge tone={aiStatus.tone}>
                  <StatusDot tone={aiStatus.tone} />
                  {aiStatus.label}
                </Badge>
              </dd>
            </div>

            <div className="flex items-center justify-between gap-3 rounded-xl border border-gray-200/70 bg-white/60 px-4 py-3.5">
              <dt className="flex items-center gap-3">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent-light text-accent-hover">
                  <HardDrive className="h-4 w-4" aria-hidden />
                </span>
                <span className="text-sm font-bold text-gray-800">
                  FX provider <span className="font-mono text-xs font-semibold text-gray-500">{data.fx_provider}</span>
                </span>
              </dt>
              <dd>
                <Badge tone="neutral">
                  <StatusDot tone="neutral" />
                  Not measured
                </Badge>
              </dd>
            </div>
          </dl>
        </SectionCard>
      </div>

      <SectionCard icon={ShieldCheck} eyebrow="Trust boundary" title="What these states mean">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="space-y-2 text-sm font-medium text-gray-600">
            <p>
              <span className="font-bold text-gray-800">Configured</span> means credentials or settings are present.
              It is <span className="font-semibold text-gray-700">not</span> proof that a provider responds or that
              billing is confirmed.
            </p>
            <p>
              <span className="font-bold text-gray-800">Operational / Degraded / Unavailable</span> describe the worker
              heartbeat, which is the only live background-health signal exposed.
            </p>
          </div>
          <div className="space-y-3">
            <UnavailableNotice title="Provider live probes">
              The platform-admin API does not perform live SMTP delivery tests or live AI provider calls.
            </UnavailableNotice>
            <UnavailableNotice title="Storage & queue depth">
              Storage backends and queue depth are not reported by the health endpoint.
            </UnavailableNotice>
          </div>
        </div>
      </SectionCard>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-gray-200/60 bg-white/60 px-5 py-4 backdrop-blur-lg">
        <p className="text-xs font-medium text-gray-500">
          Health generated at <span className="font-mono font-semibold text-gray-700">{data.generated_at}</span>
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="success">
            <StatusDot tone="success" pulse />
            API ok
          </Badge>
          <Badge tone={dbOk ? "success" : "danger"}>
            <StatusDot tone={dbOk ? "success" : "danger"} />
            DB {data.database}
          </Badge>
          <Badge tone={workerTone(heartbeat)}>
            <StatusDot tone={workerTone(heartbeat)} />
            Worker {heartbeat}
          </Badge>
        </div>
      </div>
    </div>
  );
}
