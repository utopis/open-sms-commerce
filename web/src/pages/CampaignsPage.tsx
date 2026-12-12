import { useCallback, useEffect, useState } from 'react';
import { Megaphone, Send, Trash2 } from 'lucide-react';
import { api } from '../api';
import type { Campaign, SmsSegmentMetrics } from '../types';

const SEGMENTS: Array<{ value: Campaign['segment']; label: string }> = [
  { value: 'all_opted_in', label: 'All Opted-In Subscribers' },
  { value: 'vip', label: 'VIP ($150+ LTV or VIP tag)' },
  { value: 'repeat_buyers', label: 'Repeat Buyers (2+ Orders)' },
  { value: 'abandoned_cart', label: 'Active Abandoned Carts' },
  { value: 'whatsapp_only', label: 'WhatsApp-Preferred Subscribers' },
];

export function CampaignsPage() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Composer state
  const [name, setName] = useState('');
  const [channel, setChannel] = useState<'sms' | 'whatsapp'>('sms');
  const [segment, setSegment] = useState<Campaign['segment']>('all_opted_in');
  const [discountCode, setDiscountCode] = useState('DROP15');
  const [body, setBody] = useState(
    'Hey {{first_name}}! Solstice Goods VIP drop is live now — use code DROP15 for 15% off or reply YES for your 1-tap checkout link. Reply STOP to opt out.'
  );
  const [ignoreQuiet, setIgnoreQuiet] = useState(false);

  // Live preview state
  const [previewMetrics, setPreviewMetrics] = useState<SmsSegmentMetrics | null>(null);
  const [audienceCount, setAudienceCount] = useState(0);
  const [quietCount, setQuietCount] = useState(0);

  const loadCampaigns = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listCampaigns();
      setCampaigns(res.campaigns);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load campaigns');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCampaigns();
  }, [loadCampaigns]);

  useEffect(() => {
    const timer = window.setTimeout(async () => {
      try {
        const res = await api.previewCampaign({ body, channel, segment });
        setPreviewMetrics(res.sms_metrics);
        setAudienceCount(res.audience_count);
        setQuietCount(res.currently_in_quiet_hours);
      } catch {
        // ignore transient preview error
      }
    }, 180);
    return () => window.clearTimeout(timer);
  }, [body, channel, segment]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !body.trim()) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.createCampaign({
        name: name.trim(),
        channel,
        segment,
        body: body.trim(),
        discount_code: discountCode.trim() || undefined,
      });
      setCampaigns((prev) => [res.campaign, ...prev]);
      setName('');
      setNotice(`Campaign "${res.campaign.name}" saved as draft (${res.campaign.encoding}, ${res.campaign.segment_count} segment(s)).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create campaign');
    } finally {
      setBusy(false);
    }
  };

  const handleSend = async (id: string) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.sendCampaign(id, ignoreQuiet);
      setCampaigns((prev) => prev.map((c) => (c.id === id ? res.campaign : c)));
      setNotice(
        `Broadcast finished (${res.summary.mode}): ${res.summary.sent} sent, ${res.summary.deferred_quiet_hours} deferred (quiet hours), ${res.summary.blocked} blocked (compliance).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send campaign');
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.deleteCampaign(id);
      setCampaigns((prev) => prev.filter((c) => c.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete campaign');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl sm:text-2xl font-semibold tracking-tight">Broadcast Campaigns</h1>
        <p className="text-xs sm:text-sm text-obsidian-muted mt-1">
          Create targeted SMS &amp; WhatsApp broadcasts with live GSM-7 vs. UCS-2 segment counting, audience preview, and compliance-checked dry-run sends.
        </p>
      </div>

      {error && <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-500">{error}</div>}
      {notice && <div className="card p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300">{notice}</div>}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        {/* Composer */}
        <form onSubmit={handleCreate} className="card xl:col-span-7 p-4 sm:p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Megaphone className="w-4 h-4 text-emerald-500" />
            <h2 className="text-sm font-semibold">Compose Broadcast</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="sm:col-span-2">
              <label className="block text-xs text-obsidian-muted mb-1">Campaign Name</label>
              <input
                className="input-field w-full"
                placeholder="Weekend Hydration Flash Sale"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="block text-xs text-obsidian-muted mb-1">Channel</label>
              <select
                className="input-field w-full"
                value={channel}
                onChange={(e) => setChannel(e.target.value as 'sms' | 'whatsapp')}
              >
                <option value="sms">SMS (Twilio / Gateway)</option>
                <option value="whatsapp">WhatsApp Cloud / Evolution</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-obsidian-muted mb-1">Target Segment</label>
              <select
                className="input-field w-full"
                value={segment}
                onChange={(e) => setSegment(e.target.value as Campaign['segment'])}
              >
                {SEGMENTS.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs text-obsidian-muted mb-1">Optional Discount Code</label>
              <input
                className="input-field w-full sm:w-56 font-mono uppercase"
                placeholder="DROP15"
                value={discountCode}
                onChange={(e) => setDiscountCode(e.target.value)}
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs text-obsidian-muted mb-1">Message Copy</label>
              <textarea
                rows={4}
                className="input-field w-full text-xs leading-relaxed"
                value={body}
                onChange={(e) => setBody(e.target.value)}
                required
              />
              <p className="text-[11px] text-obsidian-muted mt-1">
                Tip: Emojis or smart quotes switch SMS encoding from <span className="font-mono">GSM-7</span> (160 chars/segment) to{' '}
                <span className="font-mono">UCS-2</span> (70 chars/segment). Supports <code className="font-mono">{'{{first_name}}'}</code> and{' '}
                <code className="font-mono">{'{{brand}}'}</code>.
              </p>
            </div>
          </div>

          <button type="submit" disabled={busy} className="btn-primary text-xs">
            Save Campaign Draft
          </button>
        </form>

        {/* Live GSM-7 / UCS-2 & Handset Preview */}
        <div className="card xl:col-span-5 p-4 sm:p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Live Segment &amp; Encoding Preview</h2>
            <span
              className={`px-2 py-0.5 rounded-full text-[11px] font-mono font-semibold border ${
                previewMetrics?.encoding === 'UCS-2'
                  ? 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30'
                  : 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30'
              }`}
            >
              {previewMetrics?.encoding || 'GSM-7'}
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="p-2.5 rounded-lg bg-obsidian-elevated border border-obsidian-border">
              <div className="text-[10px] text-obsidian-muted uppercase">Characters</div>
              <div className="text-base font-mono font-semibold mt-0.5">{previewMetrics?.char_count ?? 0}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-obsidian-elevated border border-obsidian-border">
              <div className="text-[10px] text-obsidian-muted uppercase">Segments</div>
              <div className="text-base font-mono font-semibold mt-0.5">{previewMetrics?.segment_count ?? 0}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-obsidian-elevated border border-obsidian-border">
              <div className="text-[10px] text-obsidian-muted uppercase">Audience</div>
              <div className="text-base font-mono font-semibold mt-0.5">{audienceCount}</div>
            </div>
          </div>

          {previewMetrics?.non_gsm_chars && previewMetrics.non_gsm_chars.length > 0 && (
            <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-[11px] text-amber-700 dark:text-amber-300">
              UCS-2 triggered by non-GSM-7 character(s):{' '}
              <span className="font-mono">{previewMetrics.non_gsm_chars.join(' ')}</span>
            </div>
          )}

          <div className="rounded-xl border border-obsidian-border bg-obsidian-elevated p-3.5 space-y-2">
            <div className="flex items-center justify-between text-[10px] text-obsidian-muted uppercase font-mono">
              <span>{channel === 'whatsapp' ? 'WhatsApp Preview' : 'SMS Preview'}</span>
              <span>{quietCount} currently in quiet hours</span>
            </div>
            <div className="rounded-lg bg-emerald-500/15 border border-emerald-500/25 p-3 text-xs leading-relaxed whitespace-pre-wrap break-words">
              {body.replace(/\{\{first_name\}\}/g, 'Maya').replace(/\{\{brand\}\}/g, 'Solstice Goods') || 'Start typing...'}
            </div>
          </div>
        </div>
      </div>

      {/* Campaign History */}
      <div className="card overflow-hidden">
        <div className="p-4 border-b border-obsidian-border flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">Campaigns ({campaigns.length})</h2>
          <label className="inline-flex items-center gap-1.5 text-xs text-obsidian-muted cursor-pointer">
            <input
              type="checkbox"
              checked={ignoreQuiet}
              onChange={(e) => setIgnoreQuiet(e.target.checked)}
              className="accent-emerald-500"
            />
            Override quiet-hours check during dry-run test
          </label>
        </div>

        {loading ? (
          <div className="p-6 h-32 animate-pulse" />
        ) : campaigns.length === 0 ? (
          <div className="p-8 text-center text-xs text-obsidian-muted">No campaigns created yet.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-obsidian-border bg-obsidian-elevated/60 text-[10px] uppercase text-obsidian-muted">
                <tr>
                  <th className="py-3 px-4">Campaign</th>
                  <th className="py-3 px-3">Channel</th>
                  <th className="py-3 px-3">Segment</th>
                  <th className="py-3 px-3">Encoding</th>
                  <th className="py-3 px-3">Status</th>
                  <th className="py-3 px-3 text-right">Sent / Deferred</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-obsidian-border">
                {campaigns.map((c) => (
                  <tr key={c.id} className="hover:bg-obsidian-elevated/40">
                    <td className="py-3 px-4">
                      <div className="font-medium">{c.name}</div>
                      <div className="text-[11px] text-obsidian-muted line-clamp-1 max-w-md">{c.body}</div>
                    </td>
                    <td className="py-3 px-3 uppercase font-mono text-[11px]">{c.channel}</td>
                    <td className="py-3 px-3 font-mono text-[11px]">{c.segment}</td>
                    <td className="py-3 px-3 font-mono text-[11px]">
                      {c.encoding} ({c.segment_count} seg)
                    </td>
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-obsidian-elevated border border-obsidian-border">
                        {c.status}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right font-mono">
                      {c.sent_count} / {c.deferred_count} def
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void handleSend(c.id)}
                          className="btn-primary py-1 px-2.5 text-[11px] inline-flex items-center gap-1"
                        >
                          <Send className="w-3 h-3" />
                          Dry-Run Send
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(c.id)}
                          className="btn-danger py-1 px-2 text-[11px]"
                          title="Delete campaign"
                        >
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
  );
}
