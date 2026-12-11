"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, CircleAlert, RefreshCw, RotateCcw, Server } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { MetricCard } from "@/components/admin/MetricCard";
import { SectionCard } from "@/components/admin/SectionCard";
import { Badge, workerTone } from "@/components/admin/StatusBadge";
import { Button } from "@/components/admin/controls";
import { BarList } from "@/components/admin/charts";
import { HealthIndicator } from "@/components/admin/panels";
import { InlineError, LoadingBlock, UnavailableNotice } from "@/components/admin/feedback";
import { formatApiErrorMessage, getPlatformJobsSummary, type PlatformJobSummary } from "@/lib/api";

export default function AdminJobsPage() {
  const [data, setData] = useState<PlatformJobSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await getPlatformJobsSummary());
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load job summary."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const header = (
    <AdminPageHeader
      icon={Activity}
      eyebrow="Monitoring"
      title="Background jobs"
      subtitle="Queue depth and worker posture from the platform job repositories."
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
        <LoadingBlock label="Loading job summary…" />
      </div>
    );
  }

  const heartbeat = data.worker_heartbeat_status;
  const heartbeatLabel =
    heartbeat === "ok" ? "Operational" : heartbeat === "stale" ? "Degraded" : "Unavailable";

  const distribution = [
    { label: "Pending", value: data.pending, tone: "info" as const },
    { label: "Running", value: data.running, tone: "primary" as const },
    { label: "Succeeded", value: data.succeeded, tone: "success" as const },
    { label: "Failed", value: data.failed, tone: "danger" as const },
    { label: "Cancelled", value: data.cancelled, tone: "neutral" as const },
    { label: "Retry exhausted", value: data.retry_exhausted, tone: "warning" as const },
    { label: "Abandoned (stuck running)", value: data.abandoned_running, tone: "warning" as const },
  ];

  return (
    <div className="space-y-8">
      {header}

      {error && <InlineError message={error} onRetry={() => void load()} />}

      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Pending" value={data.pending.toLocaleString()} icon={Activity} tone="info" delay={0} />
        <MetricCard label="Running" value={data.running.toLocaleString()} icon={Activity} tone="primary" delay={60} />
        <MetricCard
          label="Failed"
          value={data.failed.toLocaleString()}
          icon={CircleAlert}
          tone={data.failed > 0 ? "danger" : "success"}
          hint={data.failed > 0 ? "Requires operator attention" : "No failures recorded"}
          delay={120}
        />
        <MetricCard
          label="Retry exhausted"
          value={data.retry_exhausted.toLocaleString()}
          icon={RotateCcw}
          tone={data.retry_exhausted > 0 ? "warning" : "success"}
          delay={180}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <SectionCard
          className="lg:col-span-3"
          accent
          eyebrow="Queue"
          title="Job state distribution"
          description="Current counts across every job state."
          icon={Activity}
        >
          <BarList items={distribution} />
        </SectionCard>

        <div className="space-y-6 lg:col-span-2">
          <SectionCard icon={Server} eyebrow="Worker" title="Worker posture">
            <div className="space-y-3">
              <HealthIndicator
                icon={Server}
                label="Worker heartbeat"
                status={heartbeatLabel}
                tone={workerTone(heartbeat)}
                detail={
                  data.worker_last_seen_at ? `Last seen ${data.worker_last_seen_at}` : "No worker has reported yet"
                }
              />
              <div className="rounded-xl border border-gray-200/70 bg-white/60 px-4 py-3.5">
                <p className="text-[10px] font-bold uppercase tracking-widest text-gray-400">
                  Workers seen (5 min)
                </p>
                <p className="mt-1 font-mono text-xl font-bold tabular-nums text-gray-900">
                  {data.recent_workers.toLocaleString()}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Badge tone={workerTone(heartbeat)}>Heartbeat {heartbeat}</Badge>
                <Badge tone={data.abandoned_running > 0 ? "warning" : "neutral"}>
                  {data.abandoned_running} abandoned
                </Badge>
              </div>
            </div>
          </SectionCard>

          <SectionCard icon={RotateCcw} eyebrow="Limitations" title="Retry & failure detail">
            <div className="space-y-3">
              <UnavailableNotice title="Per-job retry">
                The platform-admin API exposes aggregate counts only. There is no per-job list or retry
                action available from this console.
              </UnavailableNotice>
              <UnavailableNotice title="Failure detail">
                Stack traces and error payloads are intentionally not exposed through the platform-admin API.
              </UnavailableNotice>
            </div>
          </SectionCard>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-gray-200/60 bg-white/60 px-5 py-4 backdrop-blur-lg">
        <p className="text-xs font-medium text-gray-500">
          Summary generated at <span className="font-mono font-semibold text-gray-700">{data.generated_at}</span>
        </p>
        <Badge tone={workerTone(heartbeat)}>Worker {heartbeat}</Badge>
      </div>
    </div>
  );
}
