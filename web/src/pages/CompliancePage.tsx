import { useCallback, useEffect, useState } from 'react';
import { Download, Plus, ShieldCheck, Trash2 } from 'lucide-react';
import { api } from '../api';
import type { ChecklistItem, ConsentEvent, Subscriber } from '../types';

export function CompliancePage() {
  const [tab, setTab] = useState<'subscribers' | 'ledger' | 'checklist'>('subscribers');
  const [subscribers, setSubscribers] = useState<Subscriber[]>([]);
  const [events, setEvents] = useState<ConsentEvent[]>([]);
  const [checklist, setChecklist] = useState<ChecklistItem[]>([]);
  const [summary, setSummary] = useState<{
    opted_in: number;
    opted_out: number;
    quiet_hours: string;
    default_timezone: string;
    rate_limit_per_number_per_hour: number;
    rate_limit_global_per_minute: number;
  } | null>(null);
  const [disclaimer, setDisclaimer] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Add subscriber form
  const [subName, setSubName] = useState('');
  const [subPhone, setSubPhone] = useState('');
  const [subTz, setSubTz] = useState('America/New_York');
  const [subChannel, setSubChannel] = useState<'sms' | 'whatsapp'>('sms');
  const [subSource, setSubSource] = useState('Checkout SMS Checkbox');

  // Keyword test simulator
  const [kwPhone, setKwPhone] = useState('+12125550102');
  const [kwBody, setKwBody] = useState('STOP');
  const [kwChannel, setKwChannel] = useState<'sms' | 'whatsapp'>('sms');

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [subRes, ledRes, chkRes] = await Promise.all([
        api.listSubscribers(),
        api.getComplianceLedger(),
        api.getChecklist(),
      ]);
      setSubscribers(subRes.subscribers);
      setEvents(ledRes.events);
      setSummary(ledRes.summary);
      setChecklist(chkRes.items);
      setDisclaimer(chkRes.disclaimer);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load compliance data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleAddSubscriber = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const res = await api.createSubscriber({
        name: subName.trim(),
        phone: subPhone.trim(),
        timezone: subTz,
        channel_pref: subChannel,
        opt_in_source: subSource.trim(),
      });
      setSubscribers((prev) => [res.subscriber, ...prev]);
      setSubName('');
      setSubPhone('');
      setNotice(`Added subscriber ${res.subscriber.name} (${res.subscriber.phone}) with consent timestamp.`);
      void loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create subscriber');
    }
  };

  const handleToggleConsent = async (sub: Subscriber) => {
    try {
      const nextStatus = sub.status === 'opted_in' ? 'opted_out' : 'opted_in';
      const res = await api.updateSubscriber(sub.id, { status: nextStatus });
      setSubscribers((prev) => prev.map((s) => (s.id === sub.id ? res.subscriber : s)));
      setNotice(`${sub.phone} status changed to ${nextStatus} and logged in consent ledger.`);
      void loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update subscriber');
    }
  };

  const handleDeleteSubscriber = async (id: string) => {
    try {
      await api.deleteSubscriber(id);
      setSubscribers((prev) => prev.filter((s) => s.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete subscriber');
    }
  };

  const handleKeywordTest = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const res = await api.testComplianceKeyword({ phone: kwPhone, body: kwBody, channel: kwChannel });
      setNotice(
        `Keyword interceptor handled "${kwBody}" -> event: ${res.event}. Auto-reply: ${res.auto_reply?.body || 'n/a'}`
      );
      void loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to test keyword');
    }
  };

  const handleChecklistStatus = async (id: string, status: ChecklistItem['status']) => {
    try {
      const res = await api.updateChecklistItem(id, status);
      setChecklist((prev) => prev.map((i) => (i.id === id ? res.item : i)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update checklist item');
    }
  };

  const doneCount = checklist.filter((i) => i.status === 'done').length;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight">Compliance &amp; Deliverability Guardrails</h1>
          <p className="text-xs sm:text-sm text-obsidian-muted mt-1">
            Server-side STOP/HELP/START interception, recipient-timezone quiet hours, rate caps, consent ledger, and US 10DLC / TCPA readiness checklist.
          </p>
        </div>
        <a href="/api/exports/subscribers.csv" className="btn-secondary inline-flex items-center gap-1.5 text-xs self-start">
          <Download className="w-3.5 h-3.5" />
          Export Subscribers CSV
        </a>
      </div>

      {/* Active Guardrails Strip */}
      {summary && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="card p-3.5">
            <div className="text-[11px] text-obsidian-muted">Opted-In / Opted-Out</div>
            <div className="mt-1 text-lg font-mono font-semibold">
              <span className="text-emerald-600 dark:text-emerald-400">{summary.opted_in}</span> /{' '}
              <span className="text-rose-500">{summary.opted_out}</span>
            </div>
          </div>
          <div className="card p-3.5">
            <div className="text-[11px] text-obsidian-muted">Quiet Hours (Local Time)</div>
            <div className="mt-1 text-lg font-mono font-semibold">{summary.quiet_hours}</div>
          </div>
          <div className="card p-3.5">
            <div className="text-[11px] text-obsidian-muted">Per-Number Cap</div>
            <div className="mt-1 text-lg font-mono font-semibold">{summary.rate_limit_per_number_per_hour} / hr</div>
          </div>
          <div className="card p-3.5">
            <div className="text-[11px] text-obsidian-muted">Global Throttle</div>
            <div className="mt-1 text-lg font-mono font-semibold">{summary.rate_limit_global_per_minute} / min</div>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2">
        <button type="button" onClick={() => setTab('subscribers')} className={tab === 'subscribers' ? 'btn-primary text-xs' : 'btn-secondary text-xs'}>
          Subscribers ({subscribers.length})
        </button>
        <button type="button" onClick={() => setTab('ledger')} className={tab === 'ledger' ? 'btn-primary text-xs' : 'btn-secondary text-xs'}>
          Consent Ledger &amp; Keyword Test ({events.length})
        </button>
        <button type="button" onClick={() => setTab('checklist')} className={tab === 'checklist' ? 'btn-primary text-xs' : 'btn-secondary text-xs'}>
          US 10DLC / TCPA Checklist ({doneCount}/{checklist.length})
        </button>
      </div>

      {error && <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-500">{error}</div>}
      {notice && <div className="card p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300">{notice}</div>}

      {loading ? (
        <div className="card p-8 h-56 animate-pulse" />
      ) : tab === 'subscribers' ? (
        <div className="space-y-4">
          <form onSubmit={handleAddSubscriber} className="card p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 items-end">
            <div>
              <label className="block text-[11px] text-obsidian-muted mb-1">Name</label>
              <input className="input-field w-full text-xs" placeholder="Morgan Reed" value={subName} onChange={(e) => setSubName(e.target.value)} required />
            </div>
            <div>
              <label className="block text-[11px] text-obsidian-muted mb-1">Phone (E.164)</label>
              <input className="input-field w-full font-mono text-xs" placeholder="+14155550155" value={subPhone} onChange={(e) => setSubPhone(e.target.value)} required />
            </div>
            <div>
              <label className="block text-[11px] text-obsidian-muted mb-1">Timezone</label>
              <select className="input-field w-full text-xs" value={subTz} onChange={(e) => setSubTz(e.target.value)}>
                <option value="America/New_York">America/New_York</option>
                <option value="America/Chicago">America/Chicago</option>
                <option value="America/Denver">America/Denver</option>
                <option value="America/Los_Angeles">America/Los_Angeles</option>
                <option value="Europe/London">Europe/London</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-obsidian-muted mb-1">Channel</label>
              <select className="input-field w-full text-xs" value={subChannel} onChange={(e) => setSubChannel(e.target.value as 'sms' | 'whatsapp')}>
                <option value="sms">SMS</option>
                <option value="whatsapp">WhatsApp</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-obsidian-muted mb-1">Opt-In Source</label>
              <input className="input-field w-full text-xs" value={subSource} onChange={(e) => setSubSource(e.target.value)} required />
            </div>
            <button type="submit" className="btn-primary text-xs inline-flex items-center justify-center gap-1">
              <Plus className="w-3.5 h-3.5" /> Add Opt-In
            </button>
          </form>

          <div className="card overflow-hidden">
            {subscribers.length === 0 ? (
              <div className="p-8 text-center text-xs text-obsidian-muted">No subscribers yet.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-obsidian-border bg-obsidian-elevated/60 text-[10px] uppercase text-obsidian-muted">
                    <tr>
                      <th className="py-3 px-4">Subscriber</th>
                      <th className="py-3 px-3">Timezone</th>
                      <th className="py-3 px-3">Channel</th>
                      <th className="py-3 px-3">Consent Source</th>
                      <th className="py-3 px-3">Status</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-obsidian-border">
                    {subscribers.map((s) => (
                      <tr key={s.id} className="hover:bg-obsidian-elevated/40">
                        <td className="py-3 px-4">
                          <div className="font-medium">{s.name}</div>
                          <div className="text-[11px] font-mono text-obsidian-muted">{s.phone}</div>
                        </td>
                        <td className="py-3 px-3 font-mono text-[11px]">{s.timezone}</td>
                        <td className="py-3 px-3 uppercase font-mono text-[11px]">{s.channel_pref}</td>
                        <td className="py-3 px-3">
                          <div>{s.opt_in_source}</div>
                          <div className="text-[10px] font-mono text-obsidian-muted">
                            {s.opted_in_at ? new Date(s.opted_in_at).toLocaleDateString() : ''}
                          </div>
                        </td>
                        <td className="py-3 px-3">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-semibold border ${
                              s.status === 'opted_in'
                                ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30'
                                : 'bg-rose-500/15 text-rose-500 border-rose-500/30'
                            }`}
                          >
                            {s.status}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <button type="button" onClick={() => void handleToggleConsent(s)} className="btn-secondary py-1 px-2 text-[11px]">
                              {s.status === 'opted_in' ? 'Opt Out' : 'Re-Opt In'}
                            </button>
                            <button type="button" onClick={() => void handleDeleteSubscriber(s.id)} className="btn-danger py-1 px-2 text-[11px]">
                              <Trash2 className="w-3 h-3" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      ) : tab === 'ledger' ? (
        <div className="space-y-4">
          <form onSubmit={handleKeywordTest} className="card p-4 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block text-[11px] text-obsidian-muted mb-1">Subscriber Phone</label>
              <input className="input-field w-full font-mono text-xs" value={kwPhone} onChange={(e) => setKwPhone(e.target.value)} required />
            </div>
            <div>
              <label className="block text-[11px] text-obsidian-muted mb-1">Keyword (STOP / HELP / START)</label>
              <select className="input-field w-full font-mono text-xs" value={kwBody} onChange={(e) => setKwBody(e.target.value)}>
                <option value="STOP">STOP (Opt-Out)</option>
                <option value="UNSUBSCRIBE">UNSUBSCRIBE (Opt-Out)</option>
                <option value="HELP">HELP (Support Info)</option>
                <option value="INFO">INFO (Support Info)</option>
                <option value="START">START (Re-Subscribe)</option>
                <option value="UNSTOP">UNSTOP (Re-Subscribe)</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-obsidian-muted mb-1">Channel</label>
              <select className="input-field w-full text-xs" value={kwChannel} onChange={(e) => setKwChannel(e.target.value as 'sms' | 'whatsapp')}>
                <option value="sms">SMS</option>
                <option value="whatsapp">WhatsApp</option>
              </select>
            </div>
            <button type="submit" className="btn-primary text-xs">
              Test Keyword Interception
            </button>
          </form>

          <div className="card overflow-hidden">
            {events.length === 0 ? (
              <div className="p-8 text-center text-xs text-obsidian-muted">No consent ledger entries yet.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-obsidian-border bg-obsidian-elevated/60 text-[10px] uppercase text-obsidian-muted">
                    <tr>
                      <th className="py-3 px-4">Timestamp</th>
                      <th className="py-3 px-3">Phone</th>
                      <th className="py-3 px-3">Event</th>
                      <th className="py-3 px-3">Keyword</th>
                      <th className="py-3 px-3">Source</th>
                      <th className="py-3 px-4">Audit Note</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-obsidian-border">
                    {events.map((ev) => (
                      <tr key={ev.id} className="hover:bg-obsidian-elevated/40">
                        <td className="py-2.5 px-4 font-mono text-[11px] whitespace-nowrap">
                          {new Date(ev.created_at).toLocaleString()}
                        </td>
                        <td className="py-2.5 px-3 font-mono text-[11px]">{ev.phone}</td>
                        <td className="py-2.5 px-3 font-semibold">{ev.event_type}</td>
                        <td className="py-2.5 px-3 font-mono text-[11px]">{ev.keyword || '—'}</td>
                        <td className="py-2.5 px-3">{ev.source}</td>
                        <td className="py-2.5 px-4 text-obsidian-muted">{ev.note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="card p-4 border-amber-500/35 bg-amber-500/10 text-xs text-amber-700 dark:text-amber-300 flex items-start gap-2.5">
            <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
            <div>
              <strong>Informational Readiness Checklist (Not Legal Advice):</strong>{' '}
              {disclaimer || 'This checklist is provided for operational preparedness only. Consult qualified counsel for US TCPA, CTIA, and carrier 10DLC compliance.'}
            </div>
          </div>

          <div className="card divide-y divide-obsidian-border">
            {checklist.length === 0 ? (
              <div className="p-8 text-center text-xs text-obsidian-muted">Checklist empty.</div>
            ) : (
              checklist.map((item) => (
                <div key={item.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-obsidian-elevated border border-obsidian-border text-obsidian-muted">
                        {item.category}
                      </span>
                      <span className="text-sm font-medium">{item.title}</span>
                    </div>
                    <p className="text-xs text-obsidian-muted">{item.description}</p>
                  </div>
                  <select
                    className="input-field text-xs shrink-0 sm:w-36"
                    value={item.status}
                    onChange={(e) => void handleChecklistStatus(item.id, e.target.value as ChecklistItem['status'])}
                  >
                    <option value="done">Done</option>
                    <option value="in_progress">In Progress</option>
                    <option value="pending">Pending</option>
                  </select>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
