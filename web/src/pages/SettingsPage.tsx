import { useCallback, useEffect, useState } from 'react';
import { RotateCcw, Save, Shield } from 'lucide-react';
import { api } from '../api';
import type { MaskedSetting } from '../types';

interface SettingsPageProps {
  onRefreshGlobal: () => void;
}

const GROUP_LABELS: Record<string, string> = {
  general: 'Store & Abandoned-Cart Defaults',
  compliance: 'Quiet Hours & Rate Throttling',
  twilio: 'Twilio Programmable SMS',
  whatsapp: 'WhatsApp Cloud API / Evolution API',
  gateway: 'Generic Webhook SMS Gateway',
  stripe: 'Stripe Payment Links',
  shopify: 'Shopify Admin & Checkout Webhooks',
  ai: 'AI Sales-Reply Engine (OpenAI-Compatible / Ollama)',
  webhooks: 'Inbound Webhook Security',
};

const GROUP_ORDER = ['general', 'compliance', 'twilio', 'whatsapp', 'gateway', 'stripe', 'shopify', 'ai', 'webhooks'];

export function SettingsPage({ onRefreshGlobal }: SettingsPageProps) {
  const [settings, setSettings] = useState<MaskedSetting[]>([]);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getSettings();
      setSettings(res.settings);
      const initial: Record<string, string> = {};
      for (const s of res.settings) {
        initial[s.key] = s.masked_value;
      }
      setDrafts(initial);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load settings');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.saveSettings(drafts);
      setSettings(res.settings);
      const refreshed: Record<string, string> = {};
      for (const s of res.settings) {
        refreshed[s.key] = s.masked_value;
      }
      setDrafts(refreshed);
      setNotice(`Saved ${res.updated_keys.length} setting(s) safely to local .env.`);
      onRefreshGlobal();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings');
    } finally {
      setSaving(false);
    }
  };

  const handleResetDemo = async () => {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      await api.resetDemo();
      setNotice('Deterministic demo database restored cleanly.');
      onRefreshGlobal();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reset demo data');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="card p-8 h-64 animate-pulse" />;
  }

  return (
    <form onSubmit={handleSave} className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight">Settings &amp; API Keys</h1>
          <p className="text-xs sm:text-sm text-obsidian-muted mt-1">
            Secrets are masked, validated against newline/.env injection, written only to local <code className="font-mono">.env</code>, and never returned raw.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" disabled={saving} onClick={() => void handleResetDemo()} className="btn-secondary inline-flex items-center gap-1.5 text-xs">
            <RotateCcw className="w-3.5 h-3.5" />
            Reset Demo Data
          </button>
          <button type="submit" disabled={saving} className="btn-primary inline-flex items-center gap-1.5 text-xs">
            <Save className="w-3.5 h-3.5" />
            Save Settings
          </button>
        </div>
      </div>

      <div className="card p-3.5 border-emerald-500/30 bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
        <Shield className="w-4 h-4 shrink-0" />
        Leave carrier/payment keys blank to stay in safe dry-run DEMO mode. To clear a saved secret, empty the field and click Save.
      </div>

      {error && <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-500">{error}</div>}
      {notice && <div className="card p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300">{notice}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {GROUP_ORDER.map((group) => {
          const items = settings.filter((s) => s.group === group);
          if (items.length === 0) return null;
          return (
            <div key={group} className="card p-4 sm:p-5 space-y-3.5">
              <h2 className="text-sm font-semibold border-b border-obsidian-border pb-2">{GROUP_LABELS[group] || group}</h2>
              {items.map((item) => (
                <div key={item.key} className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <label htmlFor={`env_${item.key}`} className="text-xs font-medium">
                      {item.label}
                    </label>
                    <span className="text-[10px] font-mono text-obsidian-muted">{item.key}</span>
                  </div>
                  <input
                    id={`env_${item.key}`}
                    type="text"
                    autoComplete="off"
                    className="input-field w-full font-mono text-xs"
                    placeholder={item.placeholder}
                    value={drafts[item.key] ?? ''}
                    onChange={(e) => setDrafts((prev) => ({ ...prev, [item.key]: e.target.value }))}
                  />
                  <p className="text-[11px] text-obsidian-muted">{item.help}</p>
                </div>
              ))}
            </div>
          );
        })}
      </div>
    </form>
  );
}
