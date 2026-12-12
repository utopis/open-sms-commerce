import { useCallback, useEffect, useState } from 'react';
import { ChevronDown, ChevronRight, Download, RefreshCw, Webhook } from 'lucide-react';
import { api } from '../api';
import type { IntegrationStatus, MessageItem } from '../types';

export function OutboxPage() {
  const [messages, setMessages] = useState<MessageItem[]>([]);
  const [integrations, setIntegrations] = useState<IntegrationStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Filters
  const [channel, setChannel] = useState('');
  const [direction, setDirection] = useState('');
  const [status, setStatus] = useState('');
  const [expandedId, setExpandedId] = useState<string | null>(null);

  // Webhook Tester
  const [testAdapter, setTestAdapter] = useState<'twilio' | 'whatsapp' | 'gateway'>('twilio');
  const [testPhone, setTestPhone] = useState('+12125550102');
  const [testBody, setTestBody] = useState('YES');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listOutbox({
        channel: channel || undefined,
        direction: direction || undefined,
        status: status || undefined,
      });
      setMessages(res.messages);
      setIntegrations(res.integrations);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load outbox');
    } finally {
      setLoading(false);
    }
  }, [channel, direction, status]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleTestWebhook = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      let res: { event: string };
      if (testAdapter === 'twilio') {
        res = await api.testTwilioWebhook({ From: testPhone, Body: testBody });
      } else if (testAdapter === 'whatsapp') {
        res = await api.testWhatsAppWebhook({ from_phone: testPhone, body: testBody, profile_name: 'Webhook Tester' });
      } else {
        res = await api.testGatewayWebhook({ from_phone: testPhone, body: testBody, sender_name: 'Gateway Tester' });
      }
      setNotice(`Inbound ${testAdapter} webhook processed -> event: ${res.event}`);
      void load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Webhook test failed');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight">Outbox, Adapters &amp; Payload Inspector</h1>
          <p className="text-xs sm:text-sm text-obsidian-muted mt-1">
            Inspect exact Twilio SMS, WhatsApp Cloud / Evolution API, and Generic SMS Gateway payloads in safe dry-run or live mode.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <a href="/api/exports/messages.csv" className="btn-secondary inline-flex items-center gap-1.5 text-xs">
            <Download className="w-3.5 h-3.5" />
            Messages CSV
          </a>
          <button type="button" onClick={() => void load()} className="btn-secondary p-2" title="Refresh">
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Adapter Status Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {integrations.map((integ) => (
          <div key={integ.id} className="card p-3.5 space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold">{integ.name}</span>
              <span
                className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase border ${
                  integ.mode === 'live'
                    ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30'
                    : 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30'
                }`}
              >
                {integ.mode}
              </span>
            </div>
            <p className="text-[11px] text-obsidian-muted">{integ.detail}</p>
          </div>
        ))}
      </div>

      {/* Inbound Webhook Tester */}
      <form onSubmit={handleTestWebhook} className="card p-4 space-y-3">
        <div className="flex items-center gap-2 text-xs font-semibold">
          <Webhook className="w-4 h-4 text-emerald-500" />
          Test Inbound Channel Webhook
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-2.5 items-end">
          <div>
            <label className="block text-[11px] text-obsidian-muted mb-1">Adapter Endpoint</label>
            <select
              className="input-field w-full text-xs"
              value={testAdapter}
              onChange={(e) => setTestAdapter(e.target.value as 'twilio' | 'whatsapp' | 'gateway')}
            >
              <option value="twilio">POST /api/webhooks/twilio</option>
              <option value="whatsapp">POST /api/webhooks/whatsapp</option>
              <option value="gateway">POST /api/webhooks/sms-gateway</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-obsidian-muted mb-1">From Phone</label>
            <input className="input-field w-full font-mono text-xs" value={testPhone} onChange={(e) => setTestPhone(e.target.value)} required />
          </div>
          <div>
            <label className="block text-[11px] text-obsidian-muted mb-1">Inbound Body (e.g. YES, STOP, HELP)</label>
            <input className="input-field w-full text-xs" value={testBody} onChange={(e) => setTestBody(e.target.value)} required />
          </div>
          <button type="submit" className="btn-primary text-xs">
            Send Test Webhook
          </button>
        </div>
      </form>

      {error && <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-500">{error}</div>}
      {notice && <div className="card p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300">{notice}</div>}

      {/* Outbox / Message Log */}
      <div className="card overflow-hidden">
        <div className="p-3.5 border-b border-obsidian-border flex flex-wrap items-center gap-2">
          <select className="input-field text-xs" value={channel} onChange={(e) => setChannel(e.target.value)}>
            <option value="">All Channels</option>
            <option value="sms">SMS</option>
            <option value="whatsapp">WhatsApp</option>
          </select>
          <select className="input-field text-xs" value={direction} onChange={(e) => setDirection(e.target.value)}>
            <option value="">All Directions</option>
            <option value="outbound">Outbound</option>
            <option value="inbound">Inbound</option>
          </select>
          <select className="input-field text-xs" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="dry_run">Dry Run</option>
            <option value="sent">Sent (Live)</option>
            <option value="received">Received</option>
            <option value="deferred_quiet_hours">Deferred (Quiet Hours)</option>
            <option value="blocked_opt_out">Blocked (Opt-Out)</option>
            <option value="blocked_rate_limit">Blocked (Rate Limit)</option>
          </select>
          <span className="text-xs text-obsidian-muted ml-auto">{messages.length} logged</span>
        </div>

        {loading ? (
          <div className="p-8 h-48 animate-pulse" />
        ) : messages.length === 0 ? (
          <div className="p-8 text-center text-xs text-obsidian-muted">No messages match the current filters.</div>
        ) : (
          <div className="divide-y divide-obsidian-border">
            {messages.map((m) => {
              const open = expandedId === m.id;
              return (
                <div key={m.id} className="p-3.5 hover:bg-obsidian-elevated/35 transition-colors">
                  <button
                    type="button"
                    onClick={() => setExpandedId(open ? null : m.id)}
                    className="w-full text-left flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                  >
                    <div className="flex items-start gap-2 min-w-0">
                      {open ? (
                        <ChevronDown className="w-4 h-4 text-obsidian-muted shrink-0 mt-0.5" />
                      ) : (
                        <ChevronRight className="w-4 h-4 text-obsidian-muted shrink-0 mt-0.5" />
                      )}
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap text-xs">
                          <span className="font-mono font-semibold">{m.phone}</span>
                          <span className="uppercase font-mono text-[10px] px-1.5 py-0.5 rounded bg-obsidian-elevated border border-obsidian-border">
                            {m.channel} · {m.adapter}
                          </span>
                          <span className="text-[10px] font-mono text-obsidian-muted">{m.direction}</span>
                        </div>
                        <p className="text-xs text-obsidian-muted mt-1 line-clamp-2 break-words">{m.body}</p>
                        {m.compliance_note && (
                          <p className="text-[11px] text-amber-600 dark:text-amber-400 mt-1">{m.compliance_note}</p>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0 pl-6 sm:pl-0">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-semibold border ${
                          m.status.startsWith('blocked')
                            ? 'bg-rose-500/15 text-rose-500 border-rose-500/30'
                            : m.status.startsWith('deferred')
                              ? 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30'
                              : 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30'
                        }`}
                      >
                        {m.status}
                      </span>
                      <span className="text-[10px] font-mono text-obsidian-muted">
                        {new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                      </span>
                    </div>
                  </button>

                  {open && (
                    <div className="mt-3 pl-6">
                      <div className="text-[10px] uppercase font-mono text-obsidian-muted mb-1">Exact Adapter Payload</div>
                      <pre className="text-[11px] font-mono bg-obsidian-elevated p-3 rounded-lg border border-obsidian-border overflow-x-auto max-h-64">
                        {JSON.stringify(m.payload ?? { body: m.body, external_id: m.external_id }, null, 2)}
                      </pre>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
