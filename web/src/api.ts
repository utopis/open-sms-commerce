import type {
  AbandonedCheckout,
  AnalyticsResponse,
  Campaign,
  ChecklistItem,
  ConsentEvent,
  ConversationDetail,
  ConversationSummary,
  Flow,
  FlowSimulationResponse,
  FlowStep,
  HealthResponse,
  IntegrationStatus,
  MaskedSetting,
  MessageItem,
  Product,
  SmsSegmentMetrics,
  Subscriber,
} from './types';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === 'string') {
        detail = body.detail;
      } else if (Array.isArray(body?.detail) && body.detail.length > 0) {
        detail = body.detail.map((e: { msg?: string }) => e.msg || JSON.stringify(e)).join('; ');
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<HealthResponse>('/api/health'),
  analytics: () => request<AnalyticsResponse>('/api/analytics'),
  products: () => request<{ products: Product[] }>('/api/products'),
  resetDemo: () => request<{ status: string }>('/api/demo/reset', { method: 'POST' }),

  // Conversations & Inbox
  listConversations: (params?: { channel?: string; status?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.channel) qs.set('channel', params.channel);
    if (params?.status) qs.set('status', params.status);
    if (params?.q) qs.set('q', params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<{ conversations: ConversationSummary[]; total: number }>(`/api/conversations${suffix}`);
  },
  getConversation: (id: string) => request<{ conversation: ConversationDetail }>(`/api/conversations/${id}`),
  createConversation: (payload: { phone: string; customer_name: string; channel: 'sms' | 'whatsapp'; initial_message?: string }) =>
    request<{ conversation: ConversationDetail }>('/api/conversations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateConversation: (id: string, payload: { status?: string; human_takeover?: boolean; active_discount_code?: string }) =>
    request<{ conversation: ConversationDetail }>(`/api/conversations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  postConversationMessage: (
    id: string,
    payload: { direction: 'outbound' | 'inbound'; body: string; sender_type?: string; ignore_quiet_hours?: boolean }
  ) =>
    request<{ sent?: boolean; event?: string; guardrail?: { status: string; reason: string }; conversation: ConversationDetail }>(
      `/api/conversations/${id}/messages`,
      { method: 'POST', body: JSON.stringify(payload) }
    ),
  generateAiDraft: (id: string) =>
    request<{ ai_draft: { draft: string; source: string; model: string }; conversation: ConversationDetail }>(
      `/api/conversations/${id}/ai-draft`,
      { method: 'POST' }
    ),
  sendCheckoutLink: (
    id: string,
    payload: { product_sku?: string; discount_code?: string; discount_pct?: number; provider?: string }
  ) =>
    request<{
      checkout: { checkout_url: string; total_usd: number; is_demo: boolean; provider: string; payload: Record<string, unknown> };
      conversation: ConversationDetail;
    }>(`/api/conversations/${id}/checkout-link`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  applyDiscount: (id: string, payload: { discount_code: string; discount_pct: number; send_message?: boolean }) =>
    request<{ discount_code: string; conversation: ConversationDetail }>(`/api/conversations/${id}/apply-discount`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Flows
  listFlows: () => request<{ flows: Flow[]; total: number }>('/api/flows'),
  createFlow: (payload: {
    name: string;
    description: string;
    trigger_type: Flow['trigger_type'];
    channel: Flow['channel'];
    status: Flow['status'];
    steps: FlowStep[];
  }) => request<{ flow: Flow }>('/api/flows', { method: 'POST', body: JSON.stringify(payload) }),
  updateFlow: (
    id: string,
    payload: Partial<Pick<Flow, 'name' | 'description' | 'trigger_type' | 'channel' | 'status' | 'steps'>>
  ) => request<{ flow: Flow }>(`/api/flows/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteFlow: (id: string) => request<{ status: string }>(`/api/flows/${id}`, { method: 'DELETE' }),
  duplicateFlow: (id: string) => request<{ flow: Flow }>(`/api/flows/${id}/duplicate`, { method: 'POST' }),
  simulateFlow: (
    id: string,
    payload: {
      shopper_name: string;
      phone: string;
      timezone: string;
      cart_total_usd: number;
      simulate_yes_reply: boolean;
      check_quiet_hours_now: boolean;
    }
  ) => request<FlowSimulationResponse>(`/api/flows/${id}/simulate`, { method: 'POST', body: JSON.stringify(payload) }),

  // Abandoned Checkouts
  listCheckouts: () => request<{ checkouts: AbandonedCheckout[]; total: number }>('/api/checkouts'),
  ingestShopifyCheckout: (payload: {
    phone: string;
    customer_name: string;
    email?: string;
    channel: 'sms' | 'whatsapp';
    subtotal_price: number;
    delay_minutes: number;
    discount_code?: string;
    line_items: Array<{ sku?: string; title: string; quantity: number; price: number }>;
  }) =>
    request<{ status: string; checkout: AbandonedCheckout; conversation_id: string }>('/api/webhooks/shopify/checkout', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  triggerCheckoutRecovery: (id: string, ignoreQuietHours = true) =>
    request<{ sent: boolean; guardrail: { status: string; reason: string }; checkout: AbandonedCheckout }>(
      `/api/checkouts/${id}/trigger-recovery`,
      { method: 'POST', body: JSON.stringify({ ignore_quiet_hours: ignoreQuietHours }) }
    ),
  replyYesCheckout: (id: string, provider: 'auto' | 'stripe' | 'shopify' = 'auto') =>
    request<{
      checkout_link: { checkout_url: string; is_demo: boolean; total_usd: number; provider: string; payload: Record<string, unknown> };
      checkout: AbandonedCheckout;
    }>(`/api/checkouts/${id}/reply-yes`, {
      method: 'POST',
      body: JSON.stringify({ provider, discount_pct: 10 }),
    }),
  markCheckoutRecovered: (id: string) =>
    request<{ checkout: AbandonedCheckout }>(`/api/checkouts/${id}/mark-recovered`, {
      method: 'POST',
      body: JSON.stringify({ order_id: `SH-DEMO-${Math.floor(10000 + Math.random() * 89999)}` }),
    }),
  deleteCheckout: (id: string) => request<{ status: string }>(`/api/checkouts/${id}`, { method: 'DELETE' }),

  // Campaigns
  listCampaigns: () => request<{ campaigns: Campaign[]; total: number }>('/api/campaigns'),
  previewCampaign: (payload: { body: string; channel: 'sms' | 'whatsapp'; segment: Campaign['segment'] }) =>
    request<{
      audience_count: number;
      currently_in_quiet_hours: number;
      sms_metrics: SmsSegmentMetrics;
      sample_recipients: Array<{ id: string; name: string; phone: string; timezone: string }>;
    }>('/api/campaigns/preview', { method: 'POST', body: JSON.stringify(payload) }),
  createCampaign: (payload: {
    name: string;
    channel: 'sms' | 'whatsapp';
    segment: Campaign['segment'];
    body: string;
    discount_code?: string;
  }) => request<{ campaign: Campaign }>('/api/campaigns', { method: 'POST', body: JSON.stringify(payload) }),
  deleteCampaign: (id: string) => request<{ status: string }>(`/api/campaigns/${id}`, { method: 'DELETE' }),
  sendCampaign: (id: string, ignoreQuietHours = false) =>
    request<{
      campaign: Campaign;
      summary: { total_targeted: number; sent: number; deferred_quiet_hours: number; blocked: number; mode: string };
    }>(`/api/campaigns/${id}/send`, {
      method: 'POST',
      body: JSON.stringify({ ignore_quiet_hours: ignoreQuietHours }),
    }),

  // Subscribers & Compliance
  listSubscribers: (params?: { status?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.q) qs.set('q', params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<{ subscribers: Subscriber[]; total: number }>(`/api/subscribers${suffix}`);
  },
  createSubscriber: (payload: {
    phone: string;
    name: string;
    email?: string;
    timezone: string;
    channel_pref: 'sms' | 'whatsapp';
    opt_in_source: string;
  }) => request<{ subscriber: Subscriber }>('/api/subscribers', { method: 'POST', body: JSON.stringify(payload) }),
  updateSubscriber: (id: string, payload: Partial<Pick<Subscriber, 'name' | 'status' | 'timezone' | 'channel_pref'>>) =>
    request<{ subscriber: Subscriber }>(`/api/subscribers/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteSubscriber: (id: string) => request<{ status: string }>(`/api/subscribers/${id}`, { method: 'DELETE' }),
  getComplianceLedger: () =>
    request<{
      events: ConsentEvent[];
      summary: {
        opted_in: number;
        opted_out: number;
        quiet_hours: string;
        default_timezone: string;
        rate_limit_per_number_per_hour: number;
        rate_limit_global_per_minute: number;
      };
      disclaimer: string;
    }>('/api/compliance/ledger'),
  testComplianceKeyword: (payload: { phone: string; body: string; channel: 'sms' | 'whatsapp' }) =>
    request<{ event: string; keyword?: string; auto_reply?: MessageItem; subscriber?: Subscriber }>(
      '/api/compliance/test-keyword',
      { method: 'POST', body: JSON.stringify(payload) }
    ),
  getChecklist: () =>
    request<{ items: ChecklistItem[]; progress: { done: number; total: number }; disclaimer: string }>(
      '/api/compliance/checklist'
    ),
  updateChecklistItem: (id: string, status: ChecklistItem['status']) =>
    request<{ item: ChecklistItem }>(`/api/compliance/checklist/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),

  // Outbox & Webhooks
  listOutbox: (params?: { channel?: string; status?: string; direction?: string; adapter?: string }) => {
    const qs = new URLSearchParams();
    if (params?.channel) qs.set('channel', params.channel);
    if (params?.status) qs.set('status', params.status);
    if (params?.direction) qs.set('direction', params.direction);
    if (params?.adapter) qs.set('adapter', params.adapter);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<{ messages: MessageItem[]; total: number; integrations: IntegrationStatus[] }>(`/api/outbox${suffix}`);
  },
  testTwilioWebhook: (payload: { From: string; Body: string }) =>
    request<{ event: string; inbound_message: MessageItem }>('/api/webhooks/twilio', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  testWhatsAppWebhook: (payload: { from_phone: string; body: string; profile_name?: string }) =>
    request<{ event: string; inbound_message: MessageItem }>('/api/webhooks/whatsapp', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  testGatewayWebhook: (payload: { from_phone: string; body: string; sender_name?: string }) =>
    request<{ event: string; inbound_message: MessageItem }>('/api/webhooks/sms-gateway', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Settings
  getSettings: () =>
    request<{ settings: MaskedSetting[]; integrations: IntegrationStatus[]; is_demo_data: boolean }>('/api/settings'),
  saveSettings: (values: Record<string, string>) =>
    request<{ status: string; updated_keys: string[]; settings: MaskedSetting[]; integrations: IntegrationStatus[]; is_demo_data: boolean }>(
      '/api/settings',
      { method: 'PUT', body: JSON.stringify({ values }) }
    ),
};
