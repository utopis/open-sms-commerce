import { useCallback, useEffect, useState } from 'react';
import {
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  Copy,
  GripVertical,
  Play,
  Plus,
  Save,
  ShoppingCart,
  Trash2,
  Zap,
} from 'lucide-react';
import { api } from '../api';
import type { AbandonedCheckout, Flow, FlowSimulationResponse, FlowStep } from '../types';

const STEP_TYPES: Array<{ value: FlowStep['type']; label: string }> = [
  { value: 'trigger', label: 'Trigger' },
  { value: 'wait', label: 'Wait / Timer' },
  { value: 'condition', label: 'Condition' },
  { value: 'send_sms', label: 'Send SMS' },
  { value: 'send_whatsapp', label: 'Send WhatsApp' },
  { value: 'offer_discount', label: 'Offer Discount' },
  { value: 'text_to_buy', label: 'Text-to-Buy (YES)' },
];

export function FlowsPage() {
  const [tab, setTab] = useState<'builder' | 'checkouts'>('builder');
  const [flows, setFlows] = useState<Flow[]>([]);
  const [checkouts, setCheckouts] = useState<AbandonedCheckout[]>([]);
  const [selectedFlowId, setSelectedFlowId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Editable flow state
  const [editName, setEditName] = useState('');
  const [editDesc, setEditDesc] = useState('');
  const [editChannel, setEditChannel] = useState<Flow['channel']>('sms');
  const [editStatus, setEditStatus] = useState<Flow['status']>('active');
  const [editTrigger, setEditTrigger] = useState<Flow['trigger_type']>('abandoned_checkout');
  const [editSteps, setEditSteps] = useState<FlowStep[]>([]);
  const [dragIdx, setDragIdx] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);

  // Live Trigger Simulator
  const [simName, setSimName] = useState('Jordan Brooks');
  const [simPhone, setSimPhone] = useState('+14155550199');
  const [simTz, setSimTz] = useState('America/New_York');
  const [simTotal, setSimTotal] = useState(88);
  const [simYes, setSimYes] = useState(true);
  const [simResult, setSimResult] = useState<FlowSimulationResponse | null>(null);

  // Shopify Checkout Webhook Simulator
  const [chkName, setChkName] = useState('Avery Coleman');
  const [chkPhone, setChkPhone] = useState('+14155550177');
  const [chkChannel, setChkChannel] = useState<'sms' | 'whatsapp'>('sms');
  const [chkSubtotal, setChkSubtotal] = useState(96);
  const [chkDelay, setChkDelay] = useState(30);
  const [lastYesPayload, setLastYesPayload] = useState<Record<string, unknown> | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [flowRes, chkRes] = await Promise.all([api.listFlows(), api.listCheckouts()]);
      setFlows(flowRes.flows);
      setCheckouts(chkRes.checkouts);
      if (flowRes.flows.length > 0 && !selectedFlowId) {
        setSelectedFlowId(flowRes.flows[0].id);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load flows');
    } finally {
      setLoading(false);
    }
  }, [selectedFlowId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const currentFlow = flows.find((f) => f.id === selectedFlowId) || null;

  useEffect(() => {
    if (currentFlow) {
      setEditName(currentFlow.name);
      setEditDesc(currentFlow.description || '');
      setEditChannel(currentFlow.channel);
      setEditStatus(currentFlow.status);
      setEditTrigger(currentFlow.trigger_type);
      setEditSteps(currentFlow.steps || []);
      setSimResult(null);
    }
  }, [currentFlow]);

  const moveStep = (from: number, to: number) => {
    if (to < 0 || to >= editSteps.length || from === to) return;
    const next = [...editSteps];
    const [moved] = next.splice(from, 1);
    next.splice(to, 0, moved);
    setEditSteps(next);
  };

  const updateStep = (idx: number, patch: Partial<FlowStep>) => {
    setEditSteps((prev) => prev.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  };

  const addStep = (type: FlowStep['type']) => {
    const step: FlowStep = {
      id: `st_${Date.now().toString(36)}`,
      type,
      label: STEP_TYPES.find((t) => t.value === type)?.label || type,
      delay_minutes: type === 'wait' ? 30 : 0,
      condition: type === 'condition' ? 'opted_in AND outside_quiet_hours' : '',
      channel: type === 'send_whatsapp' ? 'whatsapp' : 'sms',
      body:
        type === 'text_to_buy'
          ? 'Hey {{first_name}}, reply YES to grab your {{brand}} cart ({{cart_total}}) in 1 tap! STOP to opt out.'
          : type === 'send_sms' || type === 'send_whatsapp'
            ? 'Hey {{first_name}}, thanks for shopping {{brand}}! Reply STOP to opt out.'
            : '',
      discount_code: type === 'offer_discount' ? 'SAVE10' : null,
      discount_pct: type === 'offer_discount' ? 10 : 0,
      product_sku: null,
    };
    setEditSteps((prev) => [...prev, step]);
  };

  const handleSaveFlow = async () => {
    if (!currentFlow) return;
    setSaving(true);
    setNotice(null);
    setError(null);
    try {
      const res = await api.updateFlow(currentFlow.id, {
        name: editName,
        description: editDesc,
        channel: editChannel,
        status: editStatus,
        trigger_type: editTrigger,
        steps: editSteps,
      });
      setFlows((prev) => prev.map((f) => (f.id === res.flow.id ? res.flow : f)));
      setNotice(`Saved "${res.flow.name}" (${res.flow.steps.length} steps).`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to save flow');
    } finally {
      setSaving(false);
    }
  };

  const handleCreateFlow = async () => {
    setSaving(true);
    setError(null);
    try {
      const res = await api.createFlow({
        name: 'Custom SMS Recovery Flow',
        description: 'New conversational commerce flow',
        trigger_type: 'abandoned_checkout',
        channel: 'sms',
        status: 'draft',
        steps: [
          {
            id: 'st_trig',
            type: 'trigger',
            label: 'Shopify Abandoned Checkout',
            delay_minutes: 0,
            condition: 'subtotal >= 30',
            channel: 'sms',
            body: 'Trigger on checkout webhook',
            discount_pct: 0,
          },
          {
            id: 'st_ttb',
            type: 'text_to_buy',
            label: 'Send 1-Reply Text-to-Buy',
            delay_minutes: 0,
            condition: '',
            channel: 'sms',
            body: 'Hey {{first_name}}, your {{brand}} cart ({{cart_total}}) is waiting. Reply YES for your 1-tap checkout link! STOP to opt out.',
            discount_code: 'SAVE10',
            discount_pct: 10,
          },
        ],
      });
      setFlows((prev) => [res.flow, ...prev]);
      setSelectedFlowId(res.flow.id);
      setNotice(`Created new flow "${res.flow.name}".`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to create flow');
    } finally {
      setSaving(false);
    }
  };

  const handleDuplicateFlow = async (id: string) => {
    try {
      const res = await api.duplicateFlow(id);
      setFlows((prev) => [res.flow, ...prev]);
      setSelectedFlowId(res.flow.id);
      setNotice(`Duplicated flow as "${res.flow.name}".`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to duplicate flow');
    }
  };

  const handleDeleteFlow = async (id: string) => {
    try {
      await api.deleteFlow(id);
      const remaining = flows.filter((f) => f.id !== id);
      setFlows(remaining);
      setSelectedFlowId(remaining[0]?.id ?? null);
      setNotice('Flow deleted.');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to delete flow');
    }
  };

  const handleSimulate = async () => {
    if (!currentFlow) return;
    setSaving(true);
    setError(null);
    try {
      const res = await api.simulateFlow(currentFlow.id, {
        shopper_name: simName,
        phone: simPhone,
        timezone: simTz,
        cart_total_usd: simTotal,
        simulate_yes_reply: simYes,
        check_quiet_hours_now: false,
      });
      setSimResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to simulate flow');
    } finally {
      setSaving(false);
    }
  };

  const handleIngestWebhook = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const res = await api.ingestShopifyCheckout({
        phone: chkPhone,
        customer_name: chkName,
        channel: chkChannel,
        subtotal_price: chkSubtotal,
        delay_minutes: chkDelay,
        discount_code: 'SAVE10',
        line_items: [{ sku: 'KIT-STR-01', title: 'Solstice Starter Ritual Kit', quantity: 1, price: chkSubtotal }],
      });
      setCheckouts((prev) => [res.checkout, ...prev]);
      setNotice(`Shopify checkout webhook ingested for ${chkName} (timer: ${chkDelay}m).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to ingest Shopify checkout webhook');
    } finally {
      setSaving(false);
    }
  };

  const handleTriggerRecovery = async (id: string) => {
    setSaving(true);
    try {
      const res = await api.triggerCheckoutRecovery(id, true);
      setCheckouts((prev) => prev.map((c) => (c.id === id ? res.checkout : c)));
      setNotice(
        res.sent
          ? 'Abandoned-cart Text-to-Buy message sent (awaiting shopper YES).'
          : `Guardrail held message: ${res.guardrail.reason}`
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to trigger recovery');
    } finally {
      setSaving(false);
    }
  };

  const handleReplyYes = async (id: string) => {
    setSaving(true);
    try {
      const res = await api.replyYesCheckout(id, 'auto');
      setCheckouts((prev) => prev.map((c) => (c.id === id ? res.checkout : c)));
      setLastYesPayload(res.checkout_link.payload);
      setNotice(
        `YES processed -> generated ${res.checkout_link.is_demo ? 'DEMO TEST LINK' : res.checkout_link.provider}: ${res.checkout_link.checkout_url}`
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to process YES reply');
    } finally {
      setSaving(false);
    }
  };

  const handleMarkRecovered = async (id: string) => {
    try {
      const res = await api.markCheckoutRecovered(id);
      setCheckouts((prev) => prev.map((c) => (c.id === id ? res.checkout : c)));
      setNotice(`Order marked recovered ($${res.checkout.recovered_revenue_usd.toFixed(2)} attributed).`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to mark recovered');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight">Visual Flow Builder &amp; Cart Engine</h1>
          <p className="text-xs sm:text-sm text-obsidian-muted mt-1">
            Drag-and-drop SMS &amp; WhatsApp automation templates, live trigger simulator, and Shopify Text-to-Buy checkout queue.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setTab('builder')}
            className={tab === 'builder' ? 'btn-primary text-xs' : 'btn-secondary text-xs'}
          >
            Flow Builder ({flows.length})
          </button>
          <button
            type="button"
            onClick={() => setTab('checkouts')}
            className={tab === 'checkouts' ? 'btn-primary text-xs inline-flex items-center gap-1.5' : 'btn-secondary text-xs inline-flex items-center gap-1.5'}
          >
            <ShoppingCart className="w-3.5 h-3.5" />
            Abandoned Carts ({checkouts.length})
          </button>
        </div>
      </div>

      {error && (
        <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-600 dark:text-rose-300">{error}</div>
      )}
      {notice && (
        <div className="card p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300 break-all">
          {notice}
        </div>
      )}

      {loading ? (
        <div className="card p-8 h-64 animate-pulse" />
      ) : tab === 'builder' ? (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
          {/* Left: Flows & Templates */}
          <div className="card xl:col-span-3 overflow-hidden">
            <div className="p-3 border-b border-obsidian-border flex items-center justify-between">
              <span className="text-xs font-semibold">Flows &amp; Templates</span>
              <button type="button" onClick={() => void handleCreateFlow()} className="btn-primary py-1 px-2 text-xs inline-flex items-center gap-1">
                <Plus className="w-3 h-3" /> New
              </button>
            </div>
            {flows.length === 0 ? (
              <div className="p-6 text-center text-xs text-obsidian-muted">No flows yet. Click New to build one.</div>
            ) : (
              <div className="divide-y divide-obsidian-border">
                {flows.map((f) => {
                  const active = f.id === selectedFlowId;
                  return (
                    <div
                      key={f.id}
                      className={`p-3 cursor-pointer transition-colors ${
                        active ? 'bg-emerald-500/10 border-l-2 border-l-emerald-500' : 'hover:bg-obsidian-elevated/40'
                      }`}
                      onClick={() => setSelectedFlowId(f.id)}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold truncate">{f.name}</span>
                        <span className="text-[10px] font-mono uppercase text-obsidian-muted">{f.channel}</span>
                      </div>
                      <div className="mt-1 flex items-center justify-between text-[11px] text-obsidian-muted">
                        <span>{f.steps.length} steps · {f.status}</span>
                        <span className="font-mono text-emerald-600 dark:text-emerald-400">
                          ${f.attributed_revenue_usd.toLocaleString()}
                        </span>
                      </div>
                      <div className="mt-2 flex items-center gap-2">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            void handleDuplicateFlow(f.id);
                          }}
                          className="text-[11px] text-obsidian-muted hover:text-obsidian-text inline-flex items-center gap-1"
                        >
                          <Copy className="w-3 h-3" /> Clone
                        </button>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            void handleDeleteFlow(f.id);
                          }}
                          className="text-[11px] text-rose-500 hover:text-rose-400 inline-flex items-center gap-1"
                        >
                          <Trash2 className="w-3 h-3" /> Delete
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Center: Step Editor */}
          <div className="card xl:col-span-5 p-4 space-y-4">
            {!currentFlow ? (
              <p className="text-xs text-obsidian-muted text-center py-8">Select or create a flow to edit its steps.</p>
            ) : (
              <>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="sm:col-span-2">
                    <label className="block text-[11px] text-obsidian-muted mb-1">Flow Name</label>
                    <input className="input-field w-full text-xs" value={editName} onChange={(e) => setEditName(e.target.value)} />
                  </div>
                  <div>
                    <label className="block text-[11px] text-obsidian-muted mb-1">Channel</label>
                    <select
                      className="input-field w-full text-xs"
                      value={editChannel}
                      onChange={(e) => setEditChannel(e.target.value as Flow['channel'])}
                    >
                      <option value="sms">SMS</option>
                      <option value="whatsapp">WhatsApp</option>
                      <option value="omnichannel">Omnichannel (SMS + WhatsApp)</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] text-obsidian-muted mb-1">Status</label>
                    <select
                      className="input-field w-full text-xs"
                      value={editStatus}
                      onChange={(e) => setEditStatus(e.target.value as Flow['status'])}
                    >
                      <option value="active">Active</option>
                      <option value="paused">Paused</option>
                      <option value="draft">Draft</option>
                    </select>
                  </div>
                </div>

                {/* Steps List (Drag & Drop + Buttons) */}
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold">Steps (drag to reorder)</span>
                    <button type="button" disabled={saving} onClick={() => void handleSaveFlow()} className="btn-primary py-1.5 px-3 text-xs inline-flex items-center gap-1.5">
                      <Save className="w-3.5 h-3.5" />
                      Save Flow
                    </button>
                  </div>

                  {editSteps.length === 0 ? (
                    <div className="p-6 text-center text-xs text-obsidian-muted border border-dashed border-obsidian-border rounded-lg">
                      No steps yet. Add a step below.
                    </div>
                  ) : (
                    editSteps.map((step, idx) => (
                      <div
                        key={step.id}
                        draggable
                        onDragStart={() => setDragIdx(idx)}
                        onDragOver={(e) => e.preventDefault()}
                        onDrop={() => {
                          if (dragIdx !== null) moveStep(dragIdx, idx);
                          setDragIdx(null);
                        }}
                        className="rounded-lg border border-obsidian-border bg-obsidian-elevated/60 p-3 space-y-2"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2 min-w-0">
                            <GripVertical className="w-4 h-4 text-obsidian-muted cursor-grab shrink-0" />
                            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                              {idx + 1}. {step.type}
                            </span>
                          </div>
                          <div className="flex items-center gap-1">
                            <button type="button" onClick={() => moveStep(idx, idx - 1)} className="p-1 text-obsidian-muted hover:text-obsidian-text" title="Move up">
                              <ArrowUp className="w-3.5 h-3.5" />
                            </button>
                            <button type="button" onClick={() => moveStep(idx, idx + 1)} className="p-1 text-obsidian-muted hover:text-obsidian-text" title="Move down">
                              <ArrowDown className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => setEditSteps((prev) => prev.filter((_, i) => i !== idx))}
                              className="p-1 text-rose-500 hover:text-rose-400"
                              title="Remove step"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>

                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          <input
                            className="input-field text-xs"
                            value={step.label}
                            onChange={(e) => updateStep(idx, { label: e.target.value })}
                            placeholder="Step label"
                          />
                          <select
                            className="input-field text-xs"
                            value={step.type}
                            onChange={(e) => updateStep(idx, { type: e.target.value as FlowStep['type'] })}
                          >
                            {STEP_TYPES.map((t) => (
                              <option key={t.value} value={t.value}>
                                {t.label}
                              </option>
                            ))}
                          </select>
                        </div>

                        {step.type === 'wait' && (
                          <div className="flex items-center gap-2 text-xs">
                            <span className="text-obsidian-muted">Delay (min):</span>
                            <input
                              type="number"
                              min={0}
                              className="input-field w-24 font-mono text-xs"
                              value={step.delay_minutes}
                              onChange={(e) => updateStep(idx, { delay_minutes: Number(e.target.value) || 0 })}
                            />
                          </div>
                        )}

                        {(step.type === 'offer_discount' || step.type === 'text_to_buy') && (
                          <div className="flex flex-wrap items-center gap-2 text-xs">
                            <input
                              className="input-field w-28 font-mono uppercase text-xs"
                              placeholder="SAVE10"
                              value={step.discount_code || ''}
                              onChange={(e) => updateStep(idx, { discount_code: e.target.value || null })}
                            />
                            <input
                              type="number"
                              min={0}
                              max={80}
                              className="input-field w-20 font-mono text-xs"
                              value={step.discount_pct || 0}
                              onChange={(e) => updateStep(idx, { discount_pct: Number(e.target.value) || 0 })}
                            />
                            <span className="text-obsidian-muted">% off</span>
                          </div>
                        )}

                        <textarea
                          rows={2}
                          className="input-field w-full text-xs"
                          value={step.body}
                          onChange={(e) => updateStep(idx, { body: e.target.value })}
                          placeholder="Step copy (supports {{first_name}}, {{brand}}, {{cart_total}})"
                        />
                      </div>
                    ))
                  )}

                  {/* Add Step Palette */}
                  <div className="pt-2 border-t border-obsidian-border">
                    <div className="text-[11px] text-obsidian-muted mb-2">Add step to flow:</div>
                    <div className="flex flex-wrap gap-1.5">
                      {STEP_TYPES.map((st) => (
                        <button
                          key={st.value}
                          type="button"
                          onClick={() => addStep(st.value)}
                          className="btn-secondary py-1 px-2 text-[11px] inline-flex items-center gap-1"
                        >
                          <Plus className="w-3 h-3" />
                          {st.label}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              </>
            )}
          </div>

          {/* Right: Live Trigger Simulator */}
          <div className="card xl:col-span-4 p-4 space-y-3">
            <div className="flex items-center gap-2">
              <Zap className="w-4 h-4 text-emerald-500" />
              <h2 className="text-sm font-semibold">Live Flow Trigger Simulator</h2>
            </div>
            <p className="text-xs text-obsidian-muted">
              Walk a test shopper through every step in demo mode and inspect rendered messages and Text-to-Buy checkout payloads.
            </p>
            <div className="grid grid-cols-2 gap-2">
              <input className="input-field text-xs" value={simName} onChange={(e) => setSimName(e.target.value)} placeholder="Shopper Name" />
              <input className="input-field text-xs font-mono" value={simPhone} onChange={(e) => setSimPhone(e.target.value)} placeholder="+14155550199" />
              <select className="input-field text-xs" value={simTz} onChange={(e) => setSimTz(e.target.value)}>
                <option value="America/New_York">America/New_York</option>
                <option value="America/Los_Angeles">America/Los_Angeles</option>
                <option value="America/Chicago">America/Chicago</option>
                <option value="Europe/London">Europe/London</option>
              </select>
              <input
                type="number"
                className="input-field text-xs font-mono"
                value={simTotal}
                onChange={(e) => setSimTotal(Number(e.target.value) || 44)}
                placeholder="Cart $"
              />
            </div>
            <label className="inline-flex items-center gap-2 text-xs text-obsidian-muted cursor-pointer">
              <input type="checkbox" checked={simYes} onChange={(e) => setSimYes(e.target.checked)} className="accent-emerald-500" />
              Simulate shopper replying "YES" on Text-to-Buy steps
            </label>
            <button
              type="button"
              disabled={saving || !currentFlow}
              onClick={() => void handleSimulate()}
              className="btn-primary w-full inline-flex items-center justify-center gap-1.5 text-xs"
            >
              <Play className="w-3.5 h-3.5" />
              Run Flow Simulation
            </button>

            {simResult && (
              <div className="space-y-2.5 pt-2 border-t border-obsidian-border max-h-[460px] overflow-y-auto">
                <div className="text-[11px] font-mono text-obsidian-muted">
                  Local time: {simResult.shopper.local_time} · {simResult.steps_executed} steps walked
                </div>
                {simResult.trace.map((tr) => (
                  <div key={tr.step_id + tr.step_number} className="rounded-lg border border-obsidian-border bg-obsidian-elevated/70 p-2.5 text-xs space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold">
                        {tr.step_number}. {tr.label}
                      </span>
                      <span className="text-[10px] font-mono text-emerald-600 dark:text-emerald-400">+{tr.elapsed_minutes}m</span>
                    </div>
                    <p className="text-[11px] text-obsidian-muted">{tr.detail}</p>
                    {tr.rendered_message && (
                      <div className="p-2 rounded bg-obsidian-surface border border-obsidian-border text-[11px]">
                        {tr.rendered_message}
                        {tr.segments && (
                          <div className="mt-1 text-[10px] font-mono text-obsidian-muted">
                            {tr.segments.encoding} · {tr.segments.char_count} chars · {tr.segments.segment_count} seg
                          </div>
                        )}
                      </div>
                    )}
                    {tr.yes_reply_simulation && (
                      <div className="p-2 rounded bg-emerald-500/10 border border-emerald-500/30 text-[11px] space-y-1">
                        <div className="font-semibold text-emerald-600 dark:text-emerald-400">
                          Shopper replied "YES" → {tr.yes_reply_simulation.is_demo_link ? 'DEMO TEST LINK' : tr.yes_reply_simulation.provider} (${tr.yes_reply_simulation.total_usd.toFixed(2)})
                        </div>
                        <div className="font-mono text-[10px] break-all">{tr.yes_reply_simulation.checkout_url}</div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        /* Abandoned Checkouts Queue & Shopify Webhook Simulator */
        <div className="space-y-4">
          <form onSubmit={handleIngestWebhook} className="card p-4 space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div>
                <h2 className="text-sm font-semibold">Simulate Shopify Abandoned Checkout Webhook</h2>
                <p className="text-xs text-obsidian-muted">
                  Posts directly to <code className="font-mono">POST /api/webhooks/shopify/checkout</code> with configurable delay timer.
                </p>
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 items-end">
              <div>
                <label className="block text-[11px] text-obsidian-muted mb-1">Shopper Name</label>
                <input className="input-field w-full text-xs" value={chkName} onChange={(e) => setChkName(e.target.value)} required />
              </div>
              <div>
                <label className="block text-[11px] text-obsidian-muted mb-1">Phone</label>
                <input className="input-field w-full font-mono text-xs" value={chkPhone} onChange={(e) => setChkPhone(e.target.value)} required />
              </div>
              <div>
                <label className="block text-[11px] text-obsidian-muted mb-1">Channel</label>
                <select className="input-field w-full text-xs" value={chkChannel} onChange={(e) => setChkChannel(e.target.value as 'sms' | 'whatsapp')}>
                  <option value="sms">SMS</option>
                  <option value="whatsapp">WhatsApp</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] text-obsidian-muted mb-1">Cart Total ($)</label>
                <input type="number" min={1} className="input-field w-full font-mono text-xs" value={chkSubtotal} onChange={(e) => setChkSubtotal(Number(e.target.value) || 50)} />
              </div>
              <div>
                <label className="block text-[11px] text-obsidian-muted mb-1">Delay (min)</label>
                <input type="number" min={1} max={1440} className="input-field w-full font-mono text-xs" value={chkDelay} onChange={(e) => setChkDelay(Number(e.target.value) || 30)} />
              </div>
              <button type="submit" disabled={saving} className="btn-primary text-xs">
                Ingest Checkout
              </button>
            </div>
          </form>

          {lastYesPayload && (
            <div className="card p-4 space-y-2">
              <div className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                Latest Text-to-Buy Checkout Link Payload Inspection (Stripe / Shopify Draft Order)
              </div>
              <pre className="text-[11px] font-mono bg-obsidian-elevated p-3 rounded-lg border border-obsidian-border overflow-x-auto max-h-60">
                {JSON.stringify(lastYesPayload, null, 2)}
              </pre>
            </div>
          )}

          <div className="card overflow-hidden">
            {checkouts.length === 0 ? (
              <div className="p-8 text-center text-xs text-obsidian-muted">No abandoned checkouts recorded yet.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-obsidian-border bg-obsidian-elevated/60 text-[10px] uppercase text-obsidian-muted">
                    <tr>
                      <th className="py-3 px-4">Shopper</th>
                      <th className="py-3 px-3">Channel</th>
                      <th className="py-3 px-3">Cart</th>
                      <th className="py-3 px-3">Delay</th>
                      <th className="py-3 px-3">Status</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-obsidian-border">
                    {checkouts.map((c) => (
                      <tr key={c.id} className="hover:bg-obsidian-elevated/40">
                        <td className="py-3 px-4">
                          <div className="font-medium">{c.customer_name}</div>
                          <div className="text-[11px] font-mono text-obsidian-muted">{c.phone}</div>
                        </td>
                        <td className="py-3 px-3 uppercase font-mono text-[11px]">{c.channel}</td>
                        <td className="py-3 px-3">
                          <div className="font-mono font-semibold">${c.subtotal_usd.toFixed(2)}</div>
                          <div className="text-[11px] text-obsidian-muted">
                            {c.cart_items.map((i) => i.title).join(', ') || 'Cart items'}
                          </div>
                        </td>
                        <td className="py-3 px-3 font-mono">{c.delay_minutes}m</td>
                        <td className="py-3 px-3">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-semibold border ${
                              c.status === 'recovered'
                                ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30'
                                : 'bg-obsidian-elevated text-obsidian-muted border-obsidian-border'
                            }`}
                          >
                            {c.status}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-right">
                          <div className="inline-flex flex-wrap justify-end gap-1.5">
                            {c.status !== 'recovered' && (
                              <>
                                <button
                                  type="button"
                                  disabled={saving}
                                  onClick={() => void handleTriggerRecovery(c.id)}
                                  className="btn-secondary py-1 px-2 text-[11px]"
                                >
                                  Send Recovery
                                </button>
                                <button
                                  type="button"
                                  disabled={saving}
                                  onClick={() => void handleReplyYes(c.id)}
                                  className="btn-primary py-1 px-2 text-[11px]"
                                >
                                  Simulate YES
                                </button>
                                <button
                                  type="button"
                                  disabled={saving}
                                  onClick={() => void handleMarkRecovered(c.id)}
                                  className="btn-secondary py-1 px-2 text-[11px] inline-flex items-center gap-1"
                                >
                                  <CheckCircle2 className="w-3 h-3 text-emerald-500" /> Mark Paid
                                </button>
                              </>
                            )}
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
      )}
    </div>
  );
}
