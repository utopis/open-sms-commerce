export interface IntegrationStatus {
  id: string;
  name: string;
  mode: 'live' | 'demo';
  configured: boolean;
  detail: string;
}

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  port: number;
  brand_name: string;
  is_demo_data: boolean;
  has_live_keys: boolean;
  subscribers_count: number;
  flows_count: number;
  conversations_count: number;
  quiet_hours: {
    start: string;
    end: string;
    default_timezone: string;
  };
  rate_limits: {
    per_number_per_hour: number;
    global_per_minute: number;
  };
  integrations: IntegrationStatus[];
}

export interface Product {
  id: string;
  sku: string;
  title: string;
  variant: string;
  price_usd: number;
  inventory: number;
  shopify_variant_id?: string | null;
  category: string;
}

export interface Subscriber {
  id: string;
  phone: string;
  name: string;
  email?: string | null;
  timezone: string;
  channel_pref: 'sms' | 'whatsapp';
  status: 'opted_in' | 'opted_out';
  opt_in_source: string;
  opt_in_wording?: string | null;
  opted_in_at?: string | null;
  opted_out_at?: string | null;
  tags: string[];
  ltv_usd: number;
  orders_count: number;
  saved_card_last4?: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface ConsentEvent {
  id: string;
  subscriber_id?: string | null;
  phone: string;
  event_type: string;
  keyword?: string | null;
  source: string;
  channel: string;
  note?: string | null;
  created_at: string;
}

export interface FlowStep {
  id: string;
  type: 'trigger' | 'wait' | 'condition' | 'send_sms' | 'send_whatsapp' | 'offer_discount' | 'text_to_buy';
  label: string;
  delay_minutes: number;
  condition: string;
  channel: 'sms' | 'whatsapp';
  body: string;
  discount_code?: string | null;
  discount_pct: number;
  product_sku?: string | null;
}

export interface Flow {
  id: string;
  name: string;
  slug: string;
  description: string;
  trigger_type: 'abandoned_checkout' | 'post_purchase' | 'vip_drop' | 'winback' | 'keyword';
  channel: 'sms' | 'whatsapp' | 'omnichannel';
  status: 'active' | 'paused' | 'draft';
  is_template: boolean;
  steps: FlowStep[];
  enrolled_count: number;
  sent_count: number;
  reply_count: number;
  click_count: number;
  opt_out_count: number;
  attributed_revenue_usd: number;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface FlowSimulationTrace {
  step_number: number;
  step_id: string;
  type: string;
  label: string;
  channel: string;
  elapsed_minutes: number;
  status: string;
  detail: string;
  rendered_message?: string | null;
  segments?: SmsSegmentMetrics | null;
  payload?: Record<string, unknown> | null;
  yes_reply_simulation?: {
    shopper_reply: string;
    checkout_url: string;
    is_demo_link: boolean;
    total_usd: number;
    provider: string;
    payload: Record<string, unknown>;
  };
}

export interface FlowSimulationResponse {
  flow_id: string;
  flow_name: string;
  is_demo_simulation: boolean;
  shopper: {
    name: string;
    phone: string;
    timezone: string;
    local_time: string;
    in_quiet_hours: boolean;
  };
  steps_executed: number;
  trace: FlowSimulationTrace[];
}

export interface SmsSegmentMetrics {
  encoding: 'GSM-7' | 'UCS-2';
  char_count: number;
  septet_count: number;
  segment_count: number;
  max_single_segment: number;
  max_concat_segment: number;
  remaining_in_segment: number;
  non_gsm_chars: string[];
}

export interface Campaign {
  id: string;
  name: string;
  channel: 'sms' | 'whatsapp';
  segment: 'all_opted_in' | 'vip' | 'repeat_buyers' | 'abandoned_cart' | 'whatsapp_only';
  body: string;
  discount_code?: string | null;
  encoding: 'GSM-7' | 'UCS-2';
  char_count: number;
  segment_count: number;
  status: string;
  recipient_count: number;
  sent_count: number;
  deferred_count: number;
  blocked_count: number;
  click_count: number;
  reply_count: number;
  attributed_revenue_usd: number;
  is_demo: boolean;
  created_at: string;
  sent_at?: string | null;
}

export interface AbandonedCheckout {
  id: string;
  external_checkout_id?: string | null;
  subscriber_id?: string | null;
  phone: string;
  customer_name: string;
  customer_email?: string | null;
  channel: 'sms' | 'whatsapp';
  cart_items: Array<{ sku?: string; title: string; quantity: number; price: number }>;
  subtotal_usd: number;
  currency: string;
  discount_code?: string | null;
  checkout_url?: string | null;
  delay_minutes: number;
  trigger_at: string;
  status: string;
  recovered_order_id?: string | null;
  recovered_revenue_usd: number;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface MessageItem {
  id: string;
  conversation_id?: string | null;
  subscriber_id?: string | null;
  phone: string;
  channel: 'sms' | 'whatsapp';
  adapter: string;
  direction: 'inbound' | 'outbound';
  sender_type: string;
  body: string;
  status: string;
  compliance_note?: string | null;
  flow_id?: string | null;
  campaign_id?: string | null;
  checkout_url?: string | null;
  discount_code?: string | null;
  payload?: Record<string, unknown> | null;
  external_id?: string | null;
  clicked: boolean;
  attributed_revenue_usd: number;
  is_demo: boolean;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  subscriber_id?: string | null;
  phone: string;
  customer_name: string;
  channel: 'sms' | 'whatsapp';
  status: 'open' | 'awaiting_yes' | 'converted' | 'closed';
  human_takeover: boolean;
  pending_checkout_id?: string | null;
  pending_product_sku?: string | null;
  active_discount_code?: string | null;
  ai_draft?: string | null;
  unread_count: number;
  last_message_at: string;
  last_message_preview?: string;
  last_message_direction?: string | null;
  subscriber_status?: string;
  subscriber_timezone?: string;
  subscriber_ltv_usd?: number;
}

export interface ConversationDetail extends ConversationSummary {
  subscriber?: Subscriber | null;
  pending_checkout?: AbandonedCheckout | null;
  messages: MessageItem[];
}

export interface ChecklistItem {
  id: string;
  category: string;
  title: string;
  description: string;
  status: 'done' | 'in_progress' | 'pending';
  updated_at: string;
}

export interface AnalyticsResponse {
  is_demo_data: boolean;
  kpis: {
    attributed_revenue_usd: number;
    recovered_checkout_revenue_usd: number;
    recovery_rate_pct: number;
    reply_rate_pct: number;
    click_rate_pct: number;
    opt_out_rate_pct: number;
    total_sent: number;
    active_subscribers: number;
    opted_out_subscribers: number;
    deferred_quiet_hours: number;
    blocked_compliance: number;
  };
  daily_trend: Array<{
    date: string;
    label: string;
    revenue_usd: number;
    sms_sent: number;
    whatsapp_sent: number;
    replies: number;
  }>;
  per_flow_roi: Array<{
    id: string;
    name: string;
    channel: string;
    trigger_type: string;
    status: string;
    enrolled_count: number;
    sent_count: number;
    reply_rate_pct: number;
    click_rate_pct: number;
    opt_out_rate_pct: number;
    attributed_revenue_usd: number;
    est_carrier_cost_usd: number;
    roi_multiple: number;
  }>;
  channel_breakdown: Array<{
    channel: string;
    messages_logged: number;
    subscribers: number;
    revenue_usd: number;
  }>;
}

export interface MaskedSetting {
  key: string;
  group: string;
  label: string;
  secret: boolean;
  placeholder: string;
  help: string;
  configured: boolean;
  masked_value: string;
}
