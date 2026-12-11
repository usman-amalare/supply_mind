"use client";

import { useCallback, useEffect, useState } from "react";
import { Ban, Coins, Cpu, RefreshCw, Sigma } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { MetricCard } from "@/components/admin/MetricCard";
import { SectionCard } from "@/components/admin/SectionCard";
import { Badge } from "@/components/admin/StatusBadge";
import { Table, TableCard, TD, TH, THead, TR } from "@/components/admin/TableCard";
import { Button } from "@/components/admin/controls";
import { BarList } from "@/components/admin/charts";
import { EmptyState, InlineError, LoadingBlock, UnavailableNotice } from "@/components/admin/feedback";
import { formatApiErrorMessage, listPlatformAiUsage, type PlatformAiUsageRow } from "@/lib/api";

/** Rows are fetched in one page so period totals are computed over the whole period. */
const FETCH_PAGE_SIZE = 100;

export default function AdminUsagePage() {
  const [items, setItems] = useState<PlatformAiUsageRow[] | null>(null);
  const [total, setTotal] = useState(0);
  const [period, setPeriod] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listPlatformAiUsage({ page: 1, page_size: FETCH_PAGE_SIZE });
      setItems(res.items);
      setTotal(res.total);
      setPeriod(res.period_filter);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load AI usage."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const header = (
    <AdminPageHeader
      icon={Cpu}
      eyebrow="Monitoring"
      title="AI usage"
      subtitle={`Model consumption per workspace${period ? ` for ${period}` : ""}.`}
      actions={
        <Button variant="ghost" icon={<RefreshCw className="h-4 w-4" aria-hidden />} onClick={() => void load()} busy={loading}>
          Refresh
        </Button>
      }
    />
  );

  if (error && items === null) {
    return (
      <div className="space-y-6">
        {header}
        <InlineError message={error} onRetry={() => void load()} />
      </div>
    );
  }

  if (items === null) {
    return (
      <div className="space-y-6">
        {header}
        <LoadingBlock label="Loading AI usage…" />
      </div>
    );
  }

  const requests = items.reduce((sum, r) => sum + r.requests, 0);
  const promptTokens = items.reduce((sum, r) => sum + r.prompt_tokens, 0);
  const completionTokens = items.reduce((sum, r) => sum + r.completion_tokens, 0);
  const blocked = items.reduce((sum, r) => sum + r.blocked_requests, 0);
  const top = [...items]
    .sort((a, b) => b.requests - a.requests)
    .slice(0, 8)
    .map((r) => ({ label: r.workspace_name, value: r.requests, tone: "primary" as const }));

  return (
    <div className="space-y-8">
      {header}

      {error && <InlineError message={error} onRetry={() => void load()} />}

      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Requests" value={requests.toLocaleString()} icon={Cpu} tone="primary" hint={period ?? "Period unavailable"} delay={0} />
        <MetricCard label="Prompt tokens" value={promptTokens.toLocaleString()} icon={Sigma} tone="info" delay={60} />
        <MetricCard label="Completion tokens" value={completionTokens.toLocaleString()} icon={Sigma} tone="deep" delay={120} />
        <MetricCard
          label="Blocked requests"
          value={blocked.toLocaleString()}
          icon={Ban}
          tone={blocked > 0 ? "warning" : "success"}
          delay={180}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <SectionCard
          className="lg:col-span-3"
          accent
          eyebrow="Ranking"
          title="Requests by workspace"
          description="Top workspaces by request volume for the current period."
          icon={Cpu}
        >
          {top.length === 0 ? (
            <EmptyState icon={Cpu} title="No usage recorded" description="No AI requests were recorded for this period." />
          ) : (
            <BarList items={top} />
          )}
        </SectionCard>

        <div className="space-y-6 lg:col-span-2">
          <SectionCard icon={Coins} eyebrow="Billing" title="Estimated vs confirmed">
            <p className="text-sm font-medium text-gray-500">
              Values shown are <span className="font-semibold text-gray-700">estimated costs</span> derived from
              configured token prices. They are not billed invoices and are not reconciled against any provider bill.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Badge tone="warning">Estimated only</Badge>
              <Badge tone="neutral">No confirmed billing feed</Badge>
            </div>
          </SectionCard>

          <SectionCard icon={Cpu} eyebrow="Coverage" title="Not exposed by the API">
            <div className="space-y-3">
              <UnavailableNotice title="Provider breakdown">
                The platform-admin API does not return per-provider request or token splits.
              </UnavailableNotice>
              <UnavailableNotice title="Historical trend">
                The API returns a single aggregated period per workspace; there is no time-series endpoint.
              </UnavailableNotice>
            </div>
          </SectionCard>
        </div>
      </div>

      <TableCard
        title="Usage by workspace"
        count={total}
        icon={Cpu}
      >
        {items.length === 0 ? (
          <EmptyState icon={Cpu} title="No usage rows" description="No workspace recorded AI usage for this period." />
        ) : (
          <>
            <Table minWidth="min-w-[56rem]">
              <THead>
                <TR>
                  <TH>Workspace</TH>
                  <TH>Period</TH>
                  <TH align="right">Requests</TH>
                  <TH align="right">Prompt tokens</TH>
                  <TH align="right">Completion tokens</TH>
                  <TH align="right">Est. cost</TH>
                  <TH align="right">Blocked</TH>
                </TR>
              </THead>
              <tbody>
                {items.map((r) => (
                  <TR key={`${r.workspace_id}-${r.period}`}>
                    <TD className="font-semibold text-gray-800">{r.workspace_name}</TD>
                    <TD mono className="text-xs text-gray-500">{r.period}</TD>
                    <TD align="right" mono>{r.requests.toLocaleString()}</TD>
                    <TD align="right" mono>{r.prompt_tokens.toLocaleString()}</TD>
                    <TD align="right" mono>{r.completion_tokens.toLocaleString()}</TD>
                    <TD align="right" mono>{r.estimated_cost ?? "—"}</TD>
                    <TD align="right" mono className={r.blocked_requests > 0 ? "text-danger" : undefined}>
                      {r.blocked_requests.toLocaleString()}
                    </TD>
                  </TR>
                ))}
              </tbody>
            </Table>
            {total > items.length && (
              <div className="border-t border-gray-100/80 px-5 py-3">
                <p className="text-xs font-medium text-gray-500">
                  Showing the first {items.length.toLocaleString()} of {total.toLocaleString()} workspace-period rows.
                </p>
              </div>
            )}
          </>
        )}
      </TableCard>
    </div>
  );
}
