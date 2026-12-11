"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Building2, ChevronRight, RefreshCw } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { Badge, workspaceTone } from "@/components/admin/StatusBadge";
import { Pagination, Table, TableCard, TD, TH, THead, TR } from "@/components/admin/TableCard";
import { Button, FilterSelect, SearchInput } from "@/components/admin/controls";
import { EmptyState, InlineError, TableSkeleton } from "@/components/admin/feedback";
import {
  formatApiErrorMessage,
  listPlatformWorkspaces,
  type PlatformWorkspaceListItem,
} from "@/lib/api";

const PAGE_SIZE = 20;

type StatusFilter = "" | "active" | "suspended";

export default function AdminWorkspacesPage() {
  const [items, setItems] = useState<PlatformWorkspaceListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [qInput, setQInput] = useState("");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<StatusFilter>("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listPlatformWorkspaces({
        page,
        page_size: PAGE_SIZE,
        q: q || undefined,
        status: status || undefined,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load workspaces."));
    } finally {
      setLoading(false);
    }
  }, [page, q, status]);

  useEffect(() => {
    void load();
  }, [load]);

  function applySearch() {
    setPage(1);
    setQ(qInput.trim());
  }

  return (
    <div className="space-y-6">
      <AdminPageHeader
        icon={Building2}
        eyebrow="Platform"
        title="Workspaces"
        subtitle={`${total.toLocaleString()} tenant workspace${total === 1 ? "" : "s"} provisioned on the platform.`}
        actions={
          <Button variant="ghost" icon={<RefreshCw className="h-4 w-4" aria-hidden />} onClick={() => void load()} busy={loading}>
            Refresh
          </Button>
        }
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchInput
          value={qInput}
          onChange={setQInput}
          onSearch={applySearch}
          placeholder="Search by workspace name"
          ariaLabel="Search workspaces"
          className="sm:max-w-md sm:flex-1"
        />
        <FilterSelect<StatusFilter>
          ariaLabel="Filter by status"
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          options={[
            { value: "", label: "All statuses" },
            { value: "active", label: "Active" },
            { value: "suspended", label: "Suspended" },
          ]}
          className="sm:w-48"
        />
        <Button onClick={applySearch}>Search</Button>
      </div>

      {error && <InlineError message={error} onRetry={() => void load()} />}

      <TableCard title="Workspaces" count={total} icon={Building2} footer={
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} busy={loading} unit="workspaces" />
      }>
        {loading ? (
          <TableSkeleton rows={8} columns={5} />
        ) : items.length === 0 ? (
          <EmptyState
            icon={Building2}
            title="No workspaces found"
            description={
              q || status
                ? "No workspace matched the current search or status filter."
                : "No workspaces have been provisioned yet."
            }
          />
        ) : (
          <Table minWidth="min-w-[58rem]">
            <THead>
              <TR>
                <TH>Workspace</TH>
                <TH>Owner</TH>
                <TH align="right">Members</TH>
                <TH>Onboarding</TH>
                <TH>Status</TH>
                <TH>Created</TH>
                <TH align="right" className="w-12" />
              </TR>
            </THead>
            <tbody>
              {items.map((w) => (
                <TR key={w.id}>
                  <TD>
                    <Link
                      href={`/admin/workspaces/${w.id}`}
                      className="font-semibold text-gray-900 transition-colors hover:text-primary"
                    >
                      {w.name}
                    </Link>
                    <p className="mt-0.5 text-xs font-medium text-gray-400">
                      {[w.industry, w.size_band].filter(Boolean).join(" · ") || "No industry recorded"}
                    </p>
                  </TD>
                  <TD className="text-gray-600">{w.owner_email ?? "—"}</TD>
                  <TD align="right" mono>{w.member_count.toLocaleString()}</TD>
                  <TD>
                    <span className="text-gray-600">{w.onboarding_step}</span>
                    {w.onboarding_completed_at && (
                      <Badge tone="success" className="ml-2">Complete</Badge>
                    )}
                  </TD>
                  <TD>
                    <Badge tone={workspaceTone(Boolean(w.suspended_at))}>
                      {w.suspended_at ? "Suspended" : "Active"}
                    </Badge>
                  </TD>
                  <TD mono className="whitespace-nowrap text-xs text-gray-500">
                    {w.created_at.slice(0, 10)}
                  </TD>
                  <TD align="right">
                    <Link
                      href={`/admin/workspaces/${w.id}`}
                      aria-label={`Open ${w.name}`}
                      className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-gray-200 bg-white text-gray-400 transition-all hover:border-primary/45 hover:text-primary active:scale-95"
                    >
                      <ChevronRight className="h-4 w-4" aria-hidden />
                    </Link>
                  </TD>
                </TR>
              ))}
            </tbody>
          </Table>
        )}
      </TableCard>
    </div>
  );
}
