"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Bot, Coins, Mail, RefreshCw, Server, Settings, ShieldCheck } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { SectionCard } from "@/components/admin/SectionCard";
import { Badge, StatusDot, boolTone, type Tone } from "@/components/admin/StatusBadge";
import { Button } from "@/components/admin/controls";
import { InlineError, LoadingBlock, UnavailableNotice } from "@/components/admin/feedback";
import { formatApiErrorMessage, getPlatformSettings, type PlatformSettingsView } from "@/lib/api";

function SettingRow({
  label,
  description,
  value,
  tone = "neutral",
  state,
}: {
  label: string;
  description?: string;
  value?: ReactNode;
  tone?: Tone;
  state: string;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-gray-200/70 bg-white/60 px-4 py-3.5 transition-shadow hover:shadow-soft">
      <div className="min-w-0">
        <p className="text-sm font-bold text-gray-800">{label}</p>
        {description && <p className="mt-0.5 text-xs font-medium text-gray-400">{description}</p>}
        {value !== undefined && (
          <p className="mt-1 font-mono text-xs font-semibold text-gray-600">{value}</p>
        )}
      </div>
      <Badge tone={tone}>
        <StatusDot tone={tone} />
        {state}
      </Badge>
    </div>
  );
}

export default function AdminSettingsPage() {
  const [data, setData] = useState<PlatformSettingsView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await getPlatformSettings());
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load platform settings."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const header = (
    <AdminPageHeader
      icon={Settings}
      eyebrow="Configuration"
      title="Settings"
      subtitle="Read-only configuration status. Secret values and the ops token are never returned."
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
        <LoadingBlock label="Loading platform settings…" />
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {header}

      {error && <InlineError message={error} onRetry={() => void load()} />}

      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="neutral">Read-only</Badge>
        <span className="text-xs font-medium text-gray-400">
          Configuration is managed through environment variables and the operator CLI, not this console.
        </span>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard icon={Server} eyebrow="Environment" title="Runtime">
          <div className="space-y-3">
            <SettingRow
              label="Application environment"
              description="Active deployment environment."
              value={data.app_env}
              state="Reported"
              tone={data.app_env === "production" ? "warning" : "info"}
            />
            <SettingRow
              label="Ops token"
              description="Operator CLI / ops endpoint credential."
              state={data.ops_token_configured ? "Configured" : "Not configured"}
              tone={boolTone(data.ops_token_configured)}
            />
          </div>
        </SectionCard>

        <SectionCard icon={Mail} eyebrow="Email" title="Transactional email">
          <div className="space-y-3">
            <SettingRow
              label="SMTP delivery"
              description="Outbound email for verification and alerts."
              state={data.smtp_enabled ? "Enabled" : "Disabled"}
              tone={data.smtp_enabled ? "success" : "neutral"}
            />
            <SettingRow
              label="SMTP credentials"
              description="Host, port, and credentials present."
              state={data.smtp_configured ? "Configured" : "Not configured"}
              tone={boolTone(data.smtp_configured)}
            />
          </div>
        </SectionCard>

        <SectionCard icon={Bot} eyebrow="AI" title="Model providers">
          <div className="space-y-3">
            <SettingRow
              label="Active provider"
              description="Provider used for generation."
              value={data.ai_provider}
              state={data.ai_live_configured ? "Live configured" : "Not configured"}
              tone={data.ai_live_configured ? "success" : "neutral"}
            />
            <SettingRow
              label="OpenAI"
              description="Credential present."
              state={data.openai_configured ? "Configured" : "Not configured"}
              tone={boolTone(data.openai_configured)}
            />
            <SettingRow
              label="OpenAI model"
              description="Model identifier set."
              state={data.openai_model_set ? "Set" : "Not set"}
              tone={boolTone(data.openai_model_set)}
            />
            <SettingRow
              label="Gemini"
              description="Credential present."
              state={data.gemini_configured ? "Configured" : "Not configured"}
              tone={boolTone(data.gemini_configured)}
            />
            <SettingRow
              label="Gemini model"
              description="Model identifier set."
              state={data.gemini_model_set ? "Set" : "Not set"}
              tone={boolTone(data.gemini_model_set)}
            />
          </div>
        </SectionCard>

        <SectionCard icon={Coins} eyebrow="Currency" title="Foreign exchange">
          <div className="space-y-3">
            <SettingRow
              label="FX provider"
              description="Rate source for currency conversion."
              value={data.fx_provider}
              state="Reported"
              tone="info"
            />
          </div>
        </SectionCard>
      </div>

      <SectionCard icon={ShieldCheck} eyebrow="Trust boundary" title="What is not editable here">
        <div className="space-y-3">
          <UnavailableNotice title="Editing configuration">
            The platform-admin API exposes configuration status only. There is no endpoint to change
            providers, models, or credentials from this console.
          </UnavailableNotice>
          <UnavailableNotice title="Secret values">
            Credentials and the ops token are never returned to the browser, only whether they are configured.
          </UnavailableNotice>
        </div>
      </SectionCard>
    </div>
  );
}
