"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ErrorBlock, LoadingBlock } from "@/components/ui/AsyncState";
import {
  formatApiErrorMessage,
  getAiUsage,
  getFxStatus,
  getWorkspace,
  getWorkspaceSettings,
  updateWorkspace,
  updateWorkspaceSettings,
  type AiUsageView,
  type FxStatusView,
  type RiskFactor,
  type WorkspaceSettingsView,
  type WorkspaceView,
} from "@/lib/api";

const FACTORS: RiskFactor[] = ["vendor_reliability", "seasonality", "fx_rate"];

export default function SettingsPage() {
  const [workspace, setWorkspace] = useState<WorkspaceView | null>(null);
  const [settings, setSettings] = useState<WorkspaceSettingsView | null>(null);
  const [fx, setFx] = useState<FxStatusView | null>(null);
  const [usage, setUsage] = useState<AiUsageView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [w, s, f, u] = await Promise.all([
        getWorkspace(),
        getWorkspaceSettings(),
        getFxStatus().catch(() => null),
        getAiUsage().catch(() => null),
      ]);
      setWorkspace(w);
      setSettings(s);
      setFx(f);
      setUsage(u);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load settings."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function saveProfile(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!workspace) return;
    const fd = new FormData(e.currentTarget);
    try {
      setWorkspace(
        await updateWorkspace({
          name: String(fd.get("name") || workspace.name),
          industry: String(fd.get("industry") || "") || null,
          size_band: String(fd.get("size_band") || "") || null,
        }),
      );
    } catch (err) {
      setError(formatApiErrorMessage(err, "Profile update failed."));
    }
  }

  async function saveFactors(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const enabled = FACTORS.filter((f) => fd.get(f) === "on");
    try {
      setSettings(await updateWorkspaceSettings({ enabled_risk_factors: enabled }));
    } catch (err) {
      setError(formatApiErrorMessage(err, "Settings update failed."));
    }
  }

  if (loading) return <LoadingBlock />;
  if (error && !workspace) return <ErrorBlock message={error} onRetry={() => void load()} />;
  if (!workspace || !settings) return <ErrorBlock message="Settings unavailable" onRetry={() => void load()} />;

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold">Settings</h2>
      {error && <p className="text-sm text-red-700">{error}</p>}
      <form className="card space-y-2" onSubmit={saveProfile}>
        <h3 className="font-bold">Workspace profile</h3>
        <p className="text-sm text-muted">
          Currency {workspace.currency} · timezone {workspace.timezone} (not editable via API)
        </p>
        <input name="name" defaultValue={workspace.name} className="w-full rounded-lg border border-line px-3 py-2" />
        <input name="industry" defaultValue={workspace.industry ?? ""} placeholder="Industry" className="w-full rounded-lg border border-line px-3 py-2" />
        <input name="size_band" defaultValue={workspace.size_band ?? ""} placeholder="Size band" className="w-full rounded-lg border border-line px-3 py-2" />
        <button type="submit" className="btn">Save profile</button>
      </form>
      <form className="card space-y-2" onSubmit={saveFactors}>
        <h3 className="font-bold">Enabled risk factors</h3>
        {FACTORS.map((f) => (
          <label key={f} className="flex gap-2 text-sm">
            <input type="checkbox" name={f} defaultChecked={settings.enabled_risk_factors.includes(f)} />
            {f}
          </label>
        ))}
        <button type="submit" className="btn">Save factors</button>
      </form>
      <section className="card">
        <h3 className="font-bold">FX status</h3>
        {fx ? (
          <p className="text-sm">
            {fx.pair}: available={String(fx.available)} stale={String(fx.stale)} provider={fx.provider}
            {fx.rate ? ` rate=${fx.rate}` : ""}
          </p>
        ) : (
          <p className="text-muted">FX status unavailable</p>
        )}
      </section>
      <section className="card">
        <h3 className="font-bold">AI usage</h3>
        {usage ? (
          <pre className="overflow-x-auto text-xs">{JSON.stringify(usage, null, 2)}</pre>
        ) : (
          <p className="text-muted">AI usage unavailable</p>
        )}
      </section>
    </div>
  );
}
