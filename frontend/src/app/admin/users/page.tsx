"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ChevronRight, RefreshCw, Shield, Users } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { Badge, boolTone } from "@/components/admin/StatusBadge";
import { Pagination, Table, TableCard, TD, TH, THead, TR } from "@/components/admin/TableCard";
import { Button, FilterSelect, SearchInput } from "@/components/admin/controls";
import { EmptyState, InlineError, TableSkeleton } from "@/components/admin/feedback";
import { formatApiErrorMessage, listPlatformUsers, type PlatformUserListItem } from "@/lib/api";

const PAGE_SIZE = 20;

type ActiveFilter = "" | "true" | "false";

export default function AdminUsersPage() {
  const [items, setItems] = useState<PlatformUserListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [qInput, setQInput] = useState("");
  const [q, setQ] = useState("");
  const [active, setActive] = useState<ActiveFilter>("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listPlatformUsers({
        page,
        page_size: PAGE_SIZE,
        q: q || undefined,
        active: active === "" ? undefined : active === "true",
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load users."));
    } finally {
      setLoading(false);
    }
  }, [active, page, q]);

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
        icon={Users}
        eyebrow="Platform"
        title="Users"
        subtitle={`${total.toLocaleString()} platform user account${total === 1 ? "" : "s"}.`}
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
          placeholder="Search by email"
          ariaLabel="Search users"
          className="sm:max-w-md sm:flex-1"
        />
        <FilterSelect<ActiveFilter>
          ariaLabel="Filter by account status"
          value={active}
          onChange={(value) => {
            setActive(value);
            setPage(1);
          }}
          options={[
            { value: "", label: "All accounts" },
            { value: "true", label: "Active" },
            { value: "false", label: "Inactive" },
          ]}
          className="sm:w-48"
        />
        <Button onClick={applySearch}>Search</Button>
      </div>

      {error && <InlineError message={error} onRetry={() => void load()} />}

      <TableCard
        title="User accounts"
        count={total}
        icon={Users}
        footer={
          <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} busy={loading} unit="users" />
        }
      >
        {loading ? (
          <TableSkeleton rows={8} columns={5} />
        ) : items.length === 0 ? (
          <EmptyState
            icon={Users}
            title="No users found"
            description={
              q || active
                ? "No user matched the current search or status filter."
                : "No user accounts exist yet."
            }
          />
        ) : (
          <Table minWidth="min-w-[54rem]">
            <THead>
              <TR>
                <TH>Email</TH>
                <TH>Status</TH>
                <TH>Platform admin</TH>
                <TH align="right">Memberships</TH>
                <TH>Email verified</TH>
                <TH align="right" className="w-12" />
              </TR>
            </THead>
            <tbody>
              {items.map((u) => (
                <TR key={u.id}>
                  <TD>
                    <Link
                      href={`/admin/users/${u.id}`}
                      className="font-semibold text-gray-900 transition-colors hover:text-primary"
                    >
                      {u.email}
                    </Link>
                    <p className="mt-0.5 font-mono text-xs font-medium text-gray-400">
                      Created {u.created_at.slice(0, 10)}
                    </p>
                  </TD>
                  <TD>
                    <Badge tone={u.is_active ? "success" : "neutral"}>
                      {u.is_active ? "Active" : "Inactive"}
                    </Badge>
                  </TD>
                  <TD>
                    {u.is_platform_admin ? (
                      <Badge tone="primary">
                        <Shield className="h-3 w-3" aria-hidden />
                        Admin
                      </Badge>
                    ) : (
                      <span className="text-xs font-semibold text-gray-400">—</span>
                    )}
                  </TD>
                  <TD align="right" mono>{u.membership_count.toLocaleString()}</TD>
                  <TD>
                    <Badge tone={boolTone(Boolean(u.email_verified_at))}>
                      {u.email_verified_at ? "Verified" : "Unverified"}
                    </Badge>
                  </TD>
                  <TD align="right">
                    <Link
                      href={`/admin/users/${u.id}`}
                      aria-label={`Open ${u.email}`}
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
