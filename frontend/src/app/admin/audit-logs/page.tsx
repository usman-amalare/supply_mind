"use client";

import { useCallback, useEffect, useState } from "react";
import { RefreshCw, ScrollText } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { Badge } from "@/components/admin/StatusBadge";
import { Pagination, Table, TableCard, TD, TH, THead, TR } from "@/components/admin/TableCard";
import { Button, SearchInput } from "@/components/admin/controls";
import { EmptyState, InlineError, TableSkeleton } from "@/components/admin/feedback";
import { formatApiErrorMessage, listPlatformAuditLogs, type PlatformAuditItem } from "@/lib/api";

const PAGE_SIZE = 25;

export default function AdminAuditPage() {
  const [items, setItems] = useState<PlatformAuditItem[]>([]);
  const [total, setTotal] = useState(0);
  const [actionInput, setActionInput] = useState("");
  const [entityInput, setEntityInput] = useState("");
  const [action, setAction] = useState("");
  const [entityType, setEntityType] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listPlatformAuditLogs({
        page,
        page_size: PAGE_SIZE,
        action: action || undefined,
        entity_type: entityType || undefined,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load audit logs."));
    } finally {
      setLoading(false);
    }
  }, [action, entityType, page]);

  useEffect(() => {
    void load();
  }, [load]);

  function applyFilters() {
    setPage(1);
    setAction(actionInput.trim());
    setEntityType(entityInput.trim());
  }

  return (
    <div className="space-y-6">
      <AdminPageHeader
        icon={ScrollText}
        eyebrow="Security"
        title="Audit logs"
        subtitle="Read-only, append-only record of platform-wide administrative and system events."
        actions={
          <Button variant="ghost" icon={<RefreshCw className="h-4 w-4" aria-hidden />} onClick={() => void load()} busy={loading}>
            Refresh
          </Button>
        }
      />

      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="primary">Read-only</Badge>
        <Badge tone="neutral">Append-only</Badge>
        <span className="text-xs font-medium text-gray-400">Audit records cannot be edited or deleted from this console.</span>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <SearchInput
          value={actionInput}
          onChange={setActionInput}
          onSearch={applyFilters}
          placeholder="Filter by action"
          ariaLabel="Filter by action"
          className="sm:max-w-xs sm:flex-1"
        />
        <SearchInput
          value={entityInput}
          onChange={setEntityInput}
          onSearch={applyFilters}
          placeholder="Filter by entity type"
          ariaLabel="Filter by entity type"
          className="sm:max-w-xs sm:flex-1"
        />
        <Button onClick={applyFilters}>Apply filters</Button>
      </div>

      {error && <InlineError message={error} onRetry={() => void load()} />}

      <TableCard
        title="Audit events"
        count={total}
        icon={ScrollText}
        footer={
          <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} busy={loading} unit="events" />
        }
      >
        {loading ? (
          <TableSkeleton rows={10} columns={5} />
        ) : items.length === 0 ? (
          <EmptyState
            icon={ScrollText}
            title="No audit events"
            description={
              action || entityType
                ? "No event matched the current filters."
                : "No platform audit events have been recorded yet."
            }
          />
        ) : (
          <Table minWidth="min-w-[62rem]">
            <THead>
              <TR>
                <TH>When</TH>
                <TH>Action</TH>
                <TH>Actor</TH>
                <TH>Entity</TH>
                <TH>Workspace</TH>
                <TH>Request</TH>
              </TR>
            </THead>
            <tbody>
              {items.map((r) => (
                <TR key={r.id}>
                  <TD mono className="whitespace-nowrap text-xs text-gray-500">{r.created_at}</TD>
                  <TD>
                    <span className="font-semibold text-gray-800">{r.action}</span>
                  </TD>
                  <TD className="text-gray-600">{r.actor ?? "—"}</TD>
                  <TD>
                    <span className="text-gray-600">{r.entity_type}</span>
                    {r.entity_id && (
                      <span className="ml-1.5 font-mono text-xs text-gray-400">{r.entity_id.slice(0, 8)}…</span>
                    )}
                  </TD>
                  <TD mono className="text-xs text-gray-500">
                    {r.workspace_id ? `${r.workspace_id.slice(0, 8)}…` : "—"}
                  </TD>
                  <TD mono className="text-xs text-gray-400">
                    {r.request_id ? r.request_id.slice(0, 8) : "—"}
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
