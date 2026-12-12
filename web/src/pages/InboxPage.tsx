import { useCallback, useEffect, useState } from 'react';
import {
  Bot,
  ExternalLink,
  Link2,
  MessageSquare,
  Plus,
  Search,
  Send,
  ShieldAlert,
  Sparkles,
  Tag,
  UserCheck,
} from 'lucide-react';
import { api } from '../api';
import type { ConversationDetail, ConversationSummary, Product } from '../types';

export function InboxPage() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ConversationDetail | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Filters
  const [channelFilter, setChannelFilter] = useState<string>('');
  const [search, setSearch] = useState('');

  // Composer & Actions
  const [composer, setComposer] = useState('');
  const [ignoreQuiet, setIgnoreQuiet] = useState(true);
  const [sending, setSending] = useState(false);
  const [simReply, setSimReply] = useState('');
  const [selectedSku, setSelectedSku] = useState('');
  const [discountCode, setDiscountCode] = useState('VIP15');
  const [discountPct, setDiscountPct] = useState(15);

  // New thread modal inline
  const [showNew, setShowNew] = useState(false);
  const [newName, setNewName] = useState('');
  const [newPhone, setNewPhone] = useState('');
  const [newChannel, setNewChannel] = useState<'sms' | 'whatsapp'>('sms');

  const loadList = useCallback(async () => {
    setLoadingList(true);
    setError(null);
    try {
      const [convRes, prodRes] = await Promise.all([
        api.listConversations({ channel: channelFilter || undefined, q: search || undefined }),
        api.products(),
      ]);
      setConversations(convRes.conversations);
      setProducts(prodRes.products);
      if (prodRes.products.length > 0 && !selectedSku) {
        setSelectedSku(prodRes.products[0].sku);
      }
      if (convRes.conversations.length > 0 && !selectedId) {
        setSelectedId(convRes.conversations[0].id);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load conversations');
    } finally {
      setLoadingList(false);
    }
  }, [channelFilter, search, selectedId, selectedSku]);

  const loadDetail = useCallback(async (id: string) => {
    setLoadingDetail(true);
    try {
      const res = await api.getConversation(id);
      setDetail(res.conversation);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load conversation thread');
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    if (selectedId) {
      void loadDetail(selectedId);
    } else {
      setDetail(null);
    }
  }, [selectedId, loadDetail]);

  const handleSendOutbound = async (bodyText?: string, senderType: 'agent' | 'ai' = 'agent') => {
    if (!detail) return;
    const text = (bodyText ?? composer).trim();
    if (!text) return;
    setSending(true);
    setNotice(null);
    setError(null);
    try {
      const res = await api.postConversationMessage(detail.id, {
        direction: 'outbound',
        body: text,
        sender_type: senderType,
        ignore_quiet_hours: ignoreQuiet,
      });
      setDetail(res.conversation);
      if (!bodyText) setComposer('');
      if (res.sent === false && res.guardrail) {
        setNotice(`Guardrail triggered (${res.guardrail.status}): ${res.guardrail.reason}`);
      } else {
        setNotice('Outbound message logged in Outbox (dry-run when carrier keys are unset).');
      }
      void loadList();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to send message');
    } finally {
      setSending(false);
    }
  };

  const handleSimulateInbound = async (textOverride?: string) => {
    if (!detail) return;
    const text = (textOverride ?? simReply).trim();
    if (!text) return;
    setSending(true);
    setNotice(null);
    setError(null);
    try {
      const res = await api.postConversationMessage(detail.id, {
        direction: 'inbound',
        body: text,
        sender_type: 'shopper',
      });
      setDetail(res.conversation);
      if (!textOverride) setSimReply('');
      setNotice(`Inbound processed: ${res.event || 'message_received'}`);
      void loadList();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to simulate shopper reply');
    } finally {
      setSending(false);
    }
  };

  const handleRegenerateAi = async () => {
    if (!detail) return;
    setSending(true);
    try {
      const res = await api.generateAiDraft(detail.id);
      setDetail(res.conversation);
      setNotice(`AI draft refreshed (${res.ai_draft.source} · ${res.ai_draft.model}).`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to generate AI draft');
    } finally {
      setSending(false);
    }
  };

  const handleSendCheckoutLink = async () => {
    if (!detail) return;
    setSending(true);
    setError(null);
    try {
      const res = await api.sendCheckoutLink(detail.id, {
        product_sku: selectedSku || undefined,
        discount_code: detail.active_discount_code || undefined,
        discount_pct: detail.active_discount_code ? 10 : 0,
      });
      setDetail(res.conversation);
      setNotice(
        `Checkout link sent (${res.checkout.is_demo ? 'DEMO TEST LINK' : res.checkout.provider} · $${res.checkout.total_usd.toFixed(2)}).`
      );
      void loadList();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to send checkout link');
    } finally {
      setSending(false);
    }
  };

  const handleApplyDiscount = async () => {
    if (!detail || !discountCode.trim()) return;
    setSending(true);
    setError(null);
    try {
      const res = await api.applyDiscount(detail.id, {
        discount_code: discountCode.trim(),
        discount_pct: discountPct,
        send_message: true,
      });
      setDetail(res.conversation);
      setNotice(`Applied discount ${res.discount_code} (${discountPct}% off) and texted shopper.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to apply discount');
    } finally {
      setSending(false);
    }
  };

  const handleToggleTakeover = async () => {
    if (!detail) return;
    try {
      const res = await api.updateConversation(detail.id, { human_takeover: !detail.human_takeover });
      setDetail(res.conversation);
      void loadList();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to toggle human takeover');
    }
  };

  const handleCreateThread = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim() || !newPhone.trim()) return;
    setSending(true);
    setError(null);
    try {
      const res = await api.createConversation({
        customer_name: newName.trim(),
        phone: newPhone.trim(),
        channel: newChannel,
      });
      setShowNew(false);
      setNewName('');
      setNewPhone('');
      setSelectedId(res.conversation.id);
      setDetail(res.conversation);
      void loadList();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create conversation');
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight">2-Way SMS &amp; WhatsApp Inbox</h1>
          <p className="text-xs sm:text-sm text-obsidian-muted mt-1">
            Catalog-grounded AI sales drafts, 1-click checkout links, discounts, human takeover, and live STOP/YES simulation.
          </p>
        </div>
        <button type="button" onClick={() => setShowNew((v) => !v)} className="btn-primary inline-flex items-center gap-1.5 text-xs self-start">
          <Plus className="w-3.5 h-3.5" />
          New Conversation
        </button>
      </div>

      {showNew && (
        <form onSubmit={handleCreateThread} className="card p-4 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
          <div>
            <label className="block text-xs text-obsidian-muted mb-1">Shopper Name</label>
            <input
              className="input-field w-full"
              placeholder="Sam Taylor"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="block text-xs text-obsidian-muted mb-1">Phone (E.164)</label>
            <input
              className="input-field w-full font-mono"
              placeholder="+14155550188"
              value={newPhone}
              onChange={(e) => setNewPhone(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="block text-xs text-obsidian-muted mb-1">Channel</label>
            <select
              className="input-field w-full"
              value={newChannel}
              onChange={(e) => setNewChannel(e.target.value as 'sms' | 'whatsapp')}
            >
              <option value="sms">SMS</option>
              <option value="whatsapp">WhatsApp</option>
            </select>
          </div>
          <div className="flex gap-2">
            <button type="submit" disabled={sending} className="btn-primary flex-1 text-xs">
              Start Thread
            </button>
            <button type="button" onClick={() => setShowNew(false)} className="btn-secondary text-xs">
              Cancel
            </button>
          </div>
        </form>
      )}

      {error && (
        <div className="card p-3 border-rose-500/40 bg-rose-500/10 text-xs text-rose-600 dark:text-rose-300">
          {error}
        </div>
      )}
      {notice && (
        <div className="card p-3 border-emerald-500/40 bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* Thread List */}
        <div className="card lg:col-span-4 overflow-hidden">
          <div className="p-3 border-b border-obsidian-border space-y-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-obsidian-muted absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                className="input-field w-full pl-8 text-xs"
                placeholder="Search shopper or phone..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            <div className="flex gap-1.5">
              {['', 'sms', 'whatsapp'].map((ch) => (
                <button
                  key={ch || 'all'}
                  type="button"
                  onClick={() => setChannelFilter(ch)}
                  className={`flex-1 py-1.5 rounded-md text-xs font-medium border transition-colors ${
                    channelFilter === ch
                      ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 border-emerald-500/35'
                      : 'bg-obsidian-elevated text-obsidian-muted border-obsidian-border'
                  }`}
                >
                  {ch === '' ? 'All' : ch === 'sms' ? 'SMS' : 'WhatsApp'}
                </button>
              ))}
            </div>
          </div>

          {loadingList ? (
            <div className="p-4 space-y-2">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-16 rounded-lg bg-obsidian-elevated animate-pulse" />
              ))}
            </div>
          ) : conversations.length === 0 ? (
            <div className="p-8 text-center text-xs text-obsidian-muted space-y-2">
              <MessageSquare className="w-6 h-6 mx-auto opacity-50" />
              <p>No conversations match your filter.</p>
            </div>
          ) : (
            <div className="divide-y divide-obsidian-border max-h-[640px] overflow-y-auto">
              {conversations.map((c) => {
                const active = c.id === selectedId;
                return (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => setSelectedId(c.id)}
                    className={`w-full text-left p-3.5 transition-colors ${
                      active ? 'bg-emerald-500/10 border-l-2 border-l-emerald-500' : 'hover:bg-obsidian-elevated/50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium truncate">{c.customer_name}</span>
                      <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-obsidian-elevated border border-obsidian-border text-obsidian-muted shrink-0">
                        {c.channel}
                      </span>
                    </div>
                    <div className="flex items-center justify-between gap-2 mt-0.5 text-[11px] text-obsidian-muted font-mono">
                      <span>{c.phone}</span>
                      {c.subscriber_status === 'opted_out' && (
                        <span className="text-rose-500 font-sans font-semibold">OPTED OUT</span>
                      )}
                    </div>
                    <p className="mt-1.5 text-xs text-obsidian-muted line-clamp-2">{c.last_message_preview || 'No messages yet'}</p>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Active Conversation & Sales Actions */}
        <div className="lg:col-span-8 space-y-4">
          {!detail ? (
            <div className="card p-10 text-center text-sm text-obsidian-muted">
              {loadingDetail ? 'Loading conversation...' : 'Select a conversation to view messages and send Text-to-Buy offers.'}
            </div>
          ) : (
            <>
              {/* Thread Header */}
              <div className="card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h2 className="text-base font-semibold truncate">{detail.customer_name}</h2>
                    <span className="text-xs font-mono text-obsidian-muted">{detail.phone}</span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] uppercase font-mono bg-obsidian-elevated border border-obsidian-border">
                      {detail.channel}
                    </span>
                    {detail.subscriber?.status === 'opted_out' && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-500/15 text-rose-500 border border-rose-500/30">
                        <ShieldAlert className="w-3 h-3" />
                        STOPPED / OPTED OUT
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-obsidian-muted mt-1 flex flex-wrap gap-3">
                    <span>TZ: {detail.subscriber?.timezone || 'America/New_York'}</span>
                    <span>LTV: ${(detail.subscriber?.ltv_usd ?? 0).toFixed(2)}</span>
                    {detail.active_discount_code && (
                      <span className="text-emerald-600 dark:text-emerald-400 font-medium">
                        Code: {detail.active_discount_code}
                      </span>
                    )}
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => void handleToggleTakeover()}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors shrink-0 ${
                    detail.human_takeover
                      ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 border-emerald-500/40'
                      : 'bg-obsidian-elevated text-obsidian-muted border-obsidian-border'
                  }`}
                >
                  {detail.human_takeover ? <UserCheck className="w-3.5 h-3.5" /> : <Bot className="w-3.5 h-3.5" />}
                  {detail.human_takeover ? 'Human Takeover ON' : 'AI Assist Mode'}
                </button>
              </div>

              {/* Instant Sales Actions */}
              <div className="card p-3.5 grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    className="input-field flex-1 min-w-[160px] text-xs"
                    value={selectedSku}
                    onChange={(e) => setSelectedSku(e.target.value)}
                  >
                    {products.map((p) => (
                      <option key={p.id} value={p.sku}>
                        {p.title} (${p.price_usd.toFixed(0)})
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={sending}
                    onClick={() => void handleSendCheckoutLink()}
                    className="btn-primary inline-flex items-center gap-1.5 text-xs"
                  >
                    <Link2 className="w-3.5 h-3.5" />
                    Send Checkout Link
                  </button>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <input
                    className="input-field w-28 font-mono uppercase text-xs"
                    value={discountCode}
                    onChange={(e) => setDiscountCode(e.target.value)}
                    placeholder="VIP15"
                  />
                  <input
                    type="number"
                    min={1}
                    max={80}
                    className="input-field w-16 font-mono text-xs"
                    value={discountPct}
                    onChange={(e) => setDiscountPct(Number(e.target.value) || 10)}
                  />
                  <span className="text-xs text-obsidian-muted">%</span>
                  <button
                    type="button"
                    disabled={sending}
                    onClick={() => void handleApplyDiscount()}
                    className="btn-secondary inline-flex items-center gap-1.5 text-xs flex-1 justify-center"
                  >
                    <Tag className="w-3.5 h-3.5" />
                    Apply Discount
                  </button>
                </div>
              </div>

              {/* Messages Transcript */}
              <div className="card p-4 space-y-3 max-h-[380px] overflow-y-auto">
                {detail.messages.length === 0 ? (
                  <p className="text-xs text-obsidian-muted text-center py-6">No messages in this thread yet.</p>
                ) : (
                  detail.messages.map((m) => {
                    const outbound = m.direction === 'outbound';
                    const blocked = m.status.startsWith('blocked') || m.status.startsWith('deferred');
                    return (
                      <div key={m.id} className={`flex flex-col ${outbound ? 'items-end' : 'items-start'}`}>
                        <div
                          className={`max-w-[85%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed border ${
                            blocked
                              ? 'bg-rose-500/10 border-rose-500/35 text-obsidian-text'
                              : outbound
                                ? 'bg-emerald-500/15 border-emerald-500/30 text-obsidian-text'
                                : 'bg-obsidian-elevated border-obsidian-border text-obsidian-text'
                          }`}
                        >
                          <div className="whitespace-pre-wrap break-words">{m.body}</div>
                          {m.checkout_url && (
                            <div className="mt-2 pt-2 border-t border-obsidian-border/60 flex items-center gap-1.5 text-[11px] font-mono text-emerald-600 dark:text-emerald-400 break-all">
                              <ExternalLink className="w-3 h-3 shrink-0" />
                              <span>{m.checkout_url}</span>
                            </div>
                          )}
                          {m.compliance_note && blocked && (
                            <div className="mt-1.5 text-[11px] text-rose-500 font-medium">{m.compliance_note}</div>
                          )}
                        </div>
                        <span className="text-[10px] text-obsidian-muted mt-1 font-mono">
                          {m.sender_type} · {m.status} · {new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </span>
                      </div>
                    );
                  })
                )}
              </div>

              {/* AI Sales-Reply Draft */}
              <div className="card p-4 space-y-2.5 border-emerald-500/25">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                    <Sparkles className="w-3.5 h-3.5" />
                    AI Sales-Reply Draft
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={sending}
                      onClick={() => void handleRegenerateAi()}
                      className="btn-secondary py-1 px-2.5 text-xs"
                    >
                      Regenerate
                    </button>
                    {detail.ai_draft && (
                      <button
                        type="button"
                        disabled={sending}
                        onClick={() => void handleSendOutbound(detail.ai_draft || '', 'ai')}
                        className="btn-primary py-1 px-2.5 text-xs"
                      >
                        Send Draft
                      </button>
                    )}
                  </div>
                </div>
                <p className="text-xs text-obsidian-muted bg-obsidian-elevated rounded-lg p-3 border border-obsidian-border">
                  {detail.ai_draft || 'Click Regenerate to draft a catalog-grounded sales reply.'}
                </p>
              </div>

              {/* Outbound Composer + Shopper Inbound Simulator */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="card p-4 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold">Send Reply ({detail.channel.toUpperCase()})</span>
                    <label className="inline-flex items-center gap-1.5 text-[11px] text-obsidian-muted cursor-pointer">
                      <input
                        type="checkbox"
                        checked={ignoreQuiet}
                        onChange={(e) => setIgnoreQuiet(e.target.checked)}
                        className="accent-emerald-500"
                      />
                      1-to-1 reply (bypass quiet hours)
                    </label>
                  </div>
                  <textarea
                    rows={3}
                    className="input-field w-full text-xs"
                    placeholder="Type an SMS or WhatsApp reply..."
                    value={composer}
                    onChange={(e) => setComposer(e.target.value)}
                  />
                  <button
                    type="button"
                    disabled={sending || !composer.trim()}
                    onClick={() => void handleSendOutbound()}
                    className="btn-primary w-full inline-flex items-center justify-center gap-1.5 text-xs"
                  >
                    <Send className="w-3.5 h-3.5" />
                    Send Message
                  </button>
                </div>

                <div className="card p-4 space-y-2.5">
                  <div className="text-xs font-semibold">Simulate Shopper Reply (Demo Test)</div>
                  <div className="flex flex-wrap gap-1.5">
                    {['YES', 'HELP', 'STOP', 'START'].map((kw) => (
                      <button
                        key={kw}
                        type="button"
                        disabled={sending}
                        onClick={() => void handleSimulateInbound(kw)}
                        className="btn-secondary py-1 px-2.5 text-[11px] font-mono"
                      >
                        Reply "{kw}"
                      </button>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <input
                      className="input-field flex-1 text-xs"
                      placeholder="Custom shopper message..."
                      value={simReply}
                      onChange={(e) => setSimReply(e.target.value)}
                    />
                    <button
                      type="button"
                      disabled={sending || !simReply.trim()}
                      onClick={() => void handleSimulateInbound()}
                      className="btn-secondary text-xs"
                    >
                      Simulate
                    </button>
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
