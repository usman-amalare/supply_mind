"use client";

import { useCallback, useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { EmptyBlock, ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import {
  advanceOnboarding,
  ApiError,
  createProduct,
  createVendor,
  formatApiErrorMessage,
  getOnboardingStatus,
  listVendors,
  setProductVendor,
  updateWorkspace,
  updateWorkspaceSettings,
  uploadSalesImport,
  type OnboardingStatus,
  type RiskFactor,
} from "@/lib/api";

const SIZE_BANDS = ["solo", "2-10", "11-50", "51-200", "200+"] as const;
const INDUSTRIES = ["retail", "wholesale", "manufacturing", "agriculture", "other"] as const;
const RISK_OPTIONS: { id: RiskFactor; label: string }[] = [
  { id: "vendor_reliability", label: "Supplier reliability" },
  { id: "seasonality", label: "Seasonality" },
  { id: "fx_rate", label: "FX rate" },
];

export default function OnboardingPage() {
  const router = useRouter();
  const titleId = useId();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [status, setStatus] = useState<OnboardingStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setLoadError(null);
    try {
      const next = await getOnboardingStatus();
      setStatus(next);
      if (next.step === "finish" || next.completed_at) {
        router.replace("/app");
      }
    } catch (err) {
      setLoadError(formatApiErrorMessage(err, "Could not load onboarding status."));
    }
  }, [router]);

  useEffect(() => {
    void reload();
  }, [reload]);

  useEffect(() => {
    const el = dialogRef.current;
    if (!el) return;
    if (!el.open) el.showModal();
    const blockCancel = (e: Event) => e.preventDefault();
    el.addEventListener("cancel", blockCancel);
    return () => el.removeEventListener("cancel", blockCancel);
  }, [status, loadError]);

  async function tryAdvance() {
    setBusy(true);
    setError(null);
    try {
      const next = await advanceOnboarding();
      setStatus(next);
      if (next.step === "finish" || next.completed_at) {
        router.replace("/app");
      }
    } catch (err) {
      if (err instanceof ApiError && err.code === "onboarding_incomplete") {
        setError(err.message + (err.details ? ` ${JSON.stringify(err.details)}` : ""));
      } else {
        setError(formatApiErrorMessage(err, "Could not advance onboarding."));
      }
      await reload();
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      className="fixed inset-0 z-50 m-0 flex h-full max-h-none w-full max-w-none items-center justify-center bg-transparent p-4 open:flex backdrop:bg-ink/55 backdrop:backdrop-blur-[2px]"
    >
      <div className="max-h-[min(90vh,40rem)] w-full max-w-lg overflow-y-auto rounded-2xl border border-line bg-white p-6 shadow-xl shadow-ink/20">
        {loadError ? (
          <ErrorBlock message={loadError} onRetry={() => void reload()} />
        ) : !status ? (
          <LoadingBlock label="Loading onboarding…" />
        ) : (
          <div className="space-y-4">
            <header>
              <p className="text-xs font-semibold uppercase tracking-wide text-blue">Workspace setup</p>
              <h2 id={titleId} className="mt-1 text-2xl font-bold text-navy">
                {stepTitle(status.step)}
              </h2>
              <p className="mt-1 text-sm text-muted">
                Step: <b>{status.step}</b>
                {status.next_step ? ` → next ${status.next_step}` : ""}
              </p>
              {status.blocking_reasons.length > 0 && (
                <ul className="mt-2 list-disc pl-5 text-sm text-amber-800">
                  {status.blocking_reasons.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              )}
            </header>

            {error && (
              <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
                {error}
              </p>
            )}

            {status.step === "company" && (
              <CompanyStep
                busy={busy}
                onSaved={async () => {
                  await reload();
                  await tryAdvance();
                }}
              />
            )}
            {status.step === "vendors" && (
              <VendorsStep
                busy={busy}
                checklist={status.checklist}
                onAdvance={() => void tryAdvance()}
                onCreated={() => void reload()}
              />
            )}
            {status.step === "products" && (
              <ProductsStep
                busy={busy}
                onAdvance={() => void tryAdvance()}
                onCreated={() => void reload()}
              />
            )}
            {status.step === "sales_history" && (
              <SalesStep busy={busy} onAdvance={() => void tryAdvance()} />
            )}
            {status.step === "risk_factors" && (
              <RiskFactorsStep
                busy={busy}
                onSaved={async () => {
                  await reload();
                  await tryAdvance();
                }}
              />
            )}
            {status.step === "finish" && (
              <EmptyBlock title="Onboarding complete">
                <button type="button" className="btn mt-3" onClick={() => router.replace("/app")}>
                  Open workspace
                </button>
              </EmptyBlock>
            )}
          </div>
        )}
      </div>
    </dialog>
  );
}

function stepTitle(step: OnboardingStatus["step"]): string {
  switch (step) {
    case "company":
      return "Company profile";
    case "vendors":
      return "Suppliers";
    case "products":
      return "Products";
    case "sales_history":
      return "Sales history";
    case "risk_factors":
      return "Risk factors";
    case "finish":
      return "You're ready";
    default:
      return "Continue setup";
  }
}

function StepBody({ children }: { children: ReactNode }) {
  return <div className="space-y-3">{children}</div>;
}

function CompanyStep({
  busy,
  onSaved,
}: {
  busy: boolean;
  onSaved: () => Promise<void>;
}) {
  const [name, setName] = useState("");
  const [industry, setIndustry] = useState<string>(INDUSTRIES[0]);
  const [sizeBand, setSizeBand] = useState<string>(SIZE_BANDS[1]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await updateWorkspace({
        name: name.trim() || undefined,
        industry,
        size_band: sizeBand,
      });
      await onSaved();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not save company profile."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="space-y-3" onSubmit={onSubmit}>
      <p className="text-sm text-muted">
        Currency (NGN) and timezone (Africa/Lagos) are set by the backend and are not editable here.
      </p>
      <label className="block text-sm font-semibold">
        Business name (optional update)
        <input
          className="mt-1 w-full rounded-lg border border-line px-3 py-2"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </label>
      <label className="block text-sm font-semibold">
        Industry
        <select
          className="mt-1 w-full rounded-lg border border-line px-3 py-2"
          value={industry}
          onChange={(e) => setIndustry(e.target.value)}
          required
        >
          {INDUSTRIES.map((i) => (
            <option key={i} value={i}>
              {i}
            </option>
          ))}
        </select>
      </label>
      <label className="block text-sm font-semibold">
        Company size
        <select
          className="mt-1 w-full rounded-lg border border-line px-3 py-2"
          value={sizeBand}
          onChange={(e) => setSizeBand(e.target.value)}
          required
        >
          {SIZE_BANDS.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </label>
      {error && <p className="text-sm text-red-700">{error}</p>}
      <button type="submit" className="btn w-full sm:w-auto" disabled={busy || saving}>
        {saving ? "Saving…" : "Save and continue"}
      </button>
    </form>
  );
}

function VendorsStep({
  busy,
  checklist,
  onAdvance,
  onCreated,
}: {
  busy: boolean;
  checklist: OnboardingStatus["checklist"];
  onAdvance: () => void;
  onCreated: () => void;
}) {
  const [name, setName] = useState("");
  const [lead, setLead] = useState("14");
  const [error, setError] = useState<string | null>(null);

  async function addVendor(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await createVendor({
        name: name.trim(),
        typical_lead_time_days: Number(lead) || 0,
        imports_goods: false,
      });
      setName("");
      onCreated();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not create supplier."));
    }
  }

  return (
    <StepBody>
      <form className="space-y-3" onSubmit={addVendor}>
        <p className="text-sm text-muted">
          Active suppliers: {checklist.active_vendor_count}. At least one is required to advance.
        </p>
        <input
          className="w-full rounded-lg border border-line px-3 py-2"
          placeholder="Supplier name"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <input
          className="w-full rounded-lg border border-line px-3 py-2"
          type="number"
          min={0}
          max={3650}
          value={lead}
          onChange={(e) => setLead(e.target.value)}
          aria-label="Typical lead time days"
        />
        {error && <p className="text-sm text-red-700">{error}</p>}
        <button type="submit" className="btn" disabled={busy}>
          Add supplier
        </button>
      </form>
      <button type="button" className="btn w-full sm:w-auto" disabled={busy} onClick={onAdvance}>
        Continue
      </button>
    </StepBody>
  );
}

function ProductsStep({
  busy,
  onAdvance,
  onCreated,
}: {
  busy: boolean;
  onAdvance: () => void;
  onCreated: () => void;
}) {
  const [sku, setSku] = useState("");
  const [name, setName] = useState("");
  const [stock, setStock] = useState("0");
  const [threshold, setThreshold] = useState("10");
  const [vendorId, setVendorId] = useState("");
  const [vendors, setVendors] = useState<{ id: string; name: string }[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void listVendors({ page_size: 100 }).then((page) => {
      setVendors(page.items.map((v) => ({ id: v.id, name: v.name })));
      if (page.items[0]) setVendorId(page.items[0].id);
    });
  }, []);

  async function addProduct(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const product = await createProduct({
        sku: sku.trim(),
        name: name.trim(),
        unit: "unit",
        reorder_threshold: threshold || "0",
        current_stock: stock || "0",
      });
      if (vendorId) {
        await setProductVendor(product.id, "primary", vendorId);
      }
      setSku("");
      setName("");
      onCreated();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not create product."));
    }
  }

  return (
    <StepBody>
      <form className="space-y-3" onSubmit={addProduct}>
        <p className="text-sm text-muted">
          Needs an active product with a primary supplier. Opening stock is set on create.
        </p>
        <input
          className="w-full rounded-lg border border-line px-3 py-2"
          placeholder="SKU"
          required
          value={sku}
          onChange={(e) => setSku(e.target.value)}
        />
        <input
          className="w-full rounded-lg border border-line px-3 py-2"
          placeholder="Product name"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <input
          className="w-full rounded-lg border border-line px-3 py-2"
          placeholder="Opening stock"
          value={stock}
          onChange={(e) => setStock(e.target.value)}
        />
        <input
          className="w-full rounded-lg border border-line px-3 py-2"
          placeholder="Reorder threshold"
          value={threshold}
          onChange={(e) => setThreshold(e.target.value)}
        />
        <select
          className="w-full rounded-lg border border-line px-3 py-2"
          value={vendorId}
          onChange={(e) => setVendorId(e.target.value)}
          required
        >
          {vendors.map((v) => (
            <option key={v.id} value={v.id}>
              {v.name}
            </option>
          ))}
        </select>
        {error && <p className="text-sm text-red-700">{error}</p>}
        <button type="submit" className="btn" disabled={busy || !vendorId}>
          Add product
        </button>
      </form>
      <button type="button" className="btn w-full sm:w-auto" disabled={busy} onClick={onAdvance}>
        Continue
      </button>
    </StepBody>
  );
}

function SalesStep({ busy, onAdvance }: { busy: boolean; onAdvance: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function onFile(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const input = e.currentTarget.elements.namedItem("file") as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    setError(null);
    setMessage(null);
    try {
      const imp = await uploadSalesImport({ file, duplicate_policy: "skip" });
      setMessage(`Import ${imp.id} status: ${imp.status}. You can commit later from Sales.`);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Upload failed."));
    }
  }

  return (
    <StepBody>
      <form className="space-y-3" onSubmit={onFile}>
        <p className="text-sm text-muted">CSV columns: sku, sale_date, quantity. You may skip.</p>
        <input type="file" name="file" accept=".csv,text/csv" />
        {error && <p className="text-sm text-red-700">{error}</p>}
        {message && <p className="text-sm text-emerald-800">{message}</p>}
        <button type="submit" className="btn" disabled={busy}>
          Upload preview
        </button>
      </form>
      <button type="button" className="btn w-full sm:w-auto" disabled={busy} onClick={onAdvance}>
        Continue
      </button>
    </StepBody>
  );
}

function RiskFactorsStep({
  busy,
  onSaved,
}: {
  busy: boolean;
  onSaved: () => Promise<void>;
}) {
  const [selected, setSelected] = useState<RiskFactor[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  function toggle(id: RiskFactor) {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await updateWorkspaceSettings({ enabled_risk_factors: selected });
      await onSaved();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not save risk factors."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="space-y-3" onSubmit={onSubmit}>
      <p className="text-sm text-muted">Empty selection is allowed by the backend.</p>
      {RISK_OPTIONS.map((o) => (
        <label key={o.id} className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={selected.includes(o.id)}
            onChange={() => toggle(o.id)}
          />
          {o.label}
        </label>
      ))}
      {error && <p className="text-sm text-red-700">{error}</p>}
      <button type="submit" className="btn w-full sm:w-auto" disabled={busy || saving}>
        {saving ? "Saving…" : "Save and finish"}
      </button>
    </form>
  );
}
