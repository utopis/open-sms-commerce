import { useCallback, useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  ArrowUpRight,
  Download,
  GitBranch,
  MessageSquare,
  RefreshCw,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';
import { api } from '../api';
import type { RoutePath } from '../components/Sidebar';
import type { AnalyticsResponse } from '../types';

interface OverviewPageProps {
  onNavigate: (r: RoutePath) => void;
}

export function OverviewPage({ onNavigate }: OverviewPageProps) {
  const [data, setData] = useState<AnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.analytics();
      setData(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load analytics');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-8 w-64 rounded bg-obsidian-elevated animate-pulse" />
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-3">
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="card p-4 h-24 animate-pulse" />
          ))}
        </div>
        <div className="card p-6 h-72 animate-pulse" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="card p-6 text-center space-y-3">
        <p className="text-sm text-rose-500">{error || 'Unable to load analytics data.'}</p>
        <button type="button" onClick={() => void load()} className="btn-secondary">
          Retry
        </button>
      </div>
    );
  }

  const { kpis } = data;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-xl sm:text-2xl font-semibold tracking-tight">Revenue Attribution &amp; Overview</h1>
            {data.is_demo_data && (
              <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30">
                DEMO METRICS
              </span>
            )}
          </div>
          <p className="text-xs sm:text-sm text-obsidian-muted mt-1">
            Attributed SMS &amp; WhatsApp revenue, abandoned-cart recovery, and server-side compliance telemetry.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button type="button" onClick={() => onNavigate('/inbox')} className="btn-primary inline-flex items-center gap-1.5 text-xs">
            <MessageSquare className="w-3.5 h-3.5" />
            Open 2-Way Inbox
          </button>
          <button type="button" onClick={() => onNavigate('/flows')} className="btn-secondary inline-flex items-center gap-1.5 text-xs">
            <GitBranch className="w-3.5 h-3.5" />
            Flow Simulator
          </button>
          <button type="button" onClick={() => void load()} className="btn-secondary p-2" title="Refresh">
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3">
        <div className="card p-4">
          <div className="flex items-center justify-between text-xs text-obsidian-muted">
            <span>Attributed Revenue {data.is_demo_data ? '(Demo)' : ''}</span>
            <TrendingUp className="w-3.5 h-3.5 text-emerald-500" />
          </div>
          <div className="mt-2 text-2xl font-semibold font-mono tracking-tight">
            ${kpis.attributed_revenue_usd.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
          <div className="mt-1 text-[11px] text-emerald-600 dark:text-emerald-400">
            {kpis.total_sent.toLocaleString()} texts sent · {kpis.active_subscribers} opted-in
          </div>
        </div>

        <div className="card p-4">
          <div className="text-xs text-obsidian-muted">Cart Recovery Rate</div>
          <div className="mt-2 text-2xl font-semibold font-mono tracking-tight">{kpis.recovery_rate_pct}%</div>
          <div className="mt-1 text-[11px] text-obsidian-muted">
            ${kpis.recovered_checkout_revenue_usd.toFixed(2)} recovered carts
          </div>
        </div>

        <div className="card p-4">
          <div className="text-xs text-obsidian-muted">2-Way Reply Rate</div>
          <div className="mt-2 text-2xl font-semibold font-mono tracking-tight">{kpis.reply_rate_pct}%</div>
          <div className="mt-1 text-[11px] text-obsidian-muted">Text-to-Buy &amp; AI replies</div>
        </div>

        <div className="card p-4">
          <div className="text-xs text-obsidian-muted">Checkout Click Rate</div>
          <div className="mt-2 text-2xl font-semibold font-mono tracking-tight">{kpis.click_rate_pct}%</div>
          <div className="mt-1 text-[11px] text-obsidian-muted">Branded checkout links</div>
        </div>

        <div className="card p-4">
          <div className="flex items-center justify-between text-xs text-obsidian-muted">
            <span>Opt-Out Rate</span>
            <ShieldAlert className="w-3.5 h-3.5 text-obsidian-muted" />
          </div>
          <div className="mt-2 text-2xl font-semibold font-mono tracking-tight">{kpis.opt_out_rate_pct}%</div>
          <div className="mt-1 text-[11px] text-obsidian-muted">
            {kpis.deferred_quiet_hours} quiet-deferred · {kpis.blocked_compliance} blocked
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="card p-4 sm:p-5 xl:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-semibold">7-Day Attributed Revenue Trend</h2>
              <p className="text-xs text-obsidian-muted">
                {data.is_demo_data ? 'Deterministic demo revenue distribution across SMS & WhatsApp.' : 'Daily attributed revenue.'}
              </p>
            </div>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.daily_trend} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <defs>
                  <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#10b981" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#10b981" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis dataKey="label" stroke="var(--chart-axis)" fontSize={11} tickLine={false} />
                <YAxis stroke="var(--chart-axis)" fontSize={11} tickLine={false} tickFormatter={(v) => `$${v}`} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--tooltip-bg)',
                    border: '1px solid var(--tooltip-border)',
                    borderRadius: '0.5rem',
                    fontSize: '12px',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="revenue_usd"
                  name="Attributed Revenue ($)"
                  stroke="#10b981"
                  strokeWidth={2}
                  fill="url(#revGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-4 sm:p-5">
          <div className="mb-4">
            <h2 className="text-sm font-semibold">Channel Revenue Split</h2>
            <p className="text-xs text-obsidian-muted">SMS vs. WhatsApp performance</p>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.channel_breakdown} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis dataKey="channel" stroke="var(--chart-axis)" fontSize={11} tickLine={false} />
                <YAxis stroke="var(--chart-axis)" fontSize={11} tickLine={false} tickFormatter={(v) => `$${v}`} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'var(--tooltip-bg)',
                    border: '1px solid var(--tooltip-border)',
                    borderRadius: '0.5rem',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="revenue_usd" name="Revenue ($)" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Per-Flow ROI Table + CSV Exports */}
      <div className="card overflow-hidden">
        <div className="p-4 sm:p-5 border-b border-obsidian-border flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold">Per-Flow ROI &amp; Deliverability</h2>
            <p className="text-xs text-obsidian-muted">
              Carrier cost estimated at $0.008/SMS and $0.015/WhatsApp message. Export any table to CSV.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <a href="/api/exports/flows.csv" className="btn-secondary inline-flex items-center gap-1.5 text-xs">
              <Download className="w-3.5 h-3.5" />
              Flows CSV
            </a>
            <a href="/api/exports/subscribers.csv" className="btn-secondary inline-flex items-center gap-1.5 text-xs">
              <Download className="w-3.5 h-3.5" />
              Subscribers CSV
            </a>
            <a href="/api/exports/messages.csv" className="btn-secondary inline-flex items-center gap-1.5 text-xs">
              <Download className="w-3.5 h-3.5" />
              Messages CSV
            </a>
          </div>
        </div>

        {data.per_flow_roi.length === 0 ? (
          <div className="p-8 text-center text-sm text-obsidian-muted">
            No flows found yet. Create your first flow in Flows &amp; Cart Engine.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-obsidian-border bg-obsidian-elevated/60 text-obsidian-muted uppercase tracking-wider text-[10px]">
                <tr>
                  <th className="py-3 px-4">Flow</th>
                  <th className="py-3 px-3">Channel</th>
                  <th className="py-3 px-3">Status</th>
                  <th className="py-3 px-3 text-right">Sent</th>
                  <th className="py-3 px-3 text-right">Reply %</th>
                  <th className="py-3 px-3 text-right">Click %</th>
                  <th className="py-3 px-3 text-right">Opt-Out %</th>
                  <th className="py-3 px-3 text-right">Revenue</th>
                  <th className="py-3 px-4 text-right">Est. ROI</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-obsidian-border">
                {data.per_flow_roi.map((row) => (
                  <tr key={row.id} className="hover:bg-obsidian-elevated/40 transition-colors">
                    <td className="py-3 px-4 font-medium text-obsidian-text">
                      <button
                        type="button"
                        onClick={() => onNavigate('/flows')}
                        className="inline-flex items-center gap-1 hover:text-emerald-500 transition-colors text-left"
                      >
                        {row.name}
                        <ArrowUpRight className="w-3 h-3 opacity-60" />
                      </button>
                    </td>
                    <td className="py-3 px-3 uppercase font-mono text-[11px]">{row.channel}</td>
                    <td className="py-3 px-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-medium border ${
                          row.status === 'active'
                            ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30'
                            : 'bg-obsidian-elevated text-obsidian-muted border-obsidian-border'
                        }`}
                      >
                        {row.status}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right font-mono">{row.sent_count.toLocaleString()}</td>
                    <td className="py-3 px-3 text-right font-mono">{row.reply_rate_pct}%</td>
                    <td className="py-3 px-3 text-right font-mono">{row.click_rate_pct}%</td>
                    <td className="py-3 px-3 text-right font-mono">{row.opt_out_rate_pct}%</td>
                    <td className="py-3 px-3 text-right font-mono font-semibold text-emerald-600 dark:text-emerald-400">
                      ${row.attributed_revenue_usd.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </td>
                    <td className="py-3 px-4 text-right font-mono">{row.roi_multiple}x</td>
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
