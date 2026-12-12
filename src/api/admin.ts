import { apiRequest } from "./client";
import {
  addAdminProductMedia,
  addAdminVariant,
  archiveAdminProduct,
  createAdminCoupon,
  createAdminProduct,
  deactivateAdminCoupon,
  deleteAdminMedia,
  deleteAdminVariant,
  fetchAdminCoupons,
  fetchAdminDashboard,
  fetchAdminInventory,
  fetchAdminOrders,
  fetchAdminProducts,
  fetchAdminRefunds,
  fetchCategories,
  processAdminRefund,
  updateAdminInventory,
  updateAdminMedia,
  updateAdminOrder,
  updateAdminProduct,
  updateAdminRefund,
  updateAdminVariant,
  uploadAdminProductMedia,
  type AdminCoupon,
  type AdminDashboard,
  type AdminInventoryItem,
  type AdminRefund,
  type ApiCategory,
  type ApiOrder,
} from "./commerce";

export {
  addAdminProductMedia,
  addAdminVariant,
  archiveAdminProduct,
  createAdminCoupon,
  createAdminProduct,
  deactivateAdminCoupon,
  deleteAdminMedia,
  deleteAdminVariant,
  fetchAdminCoupons,
  fetchAdminDashboard,
  fetchAdminInventory,
  fetchAdminOrders,
  fetchAdminProducts,
  fetchAdminRefunds,
  fetchCategories,
  processAdminRefund,
  updateAdminInventory,
  updateAdminMedia,
  updateAdminOrder,
  updateAdminProduct,
  updateAdminRefund,
  updateAdminVariant,
  uploadAdminProductMedia,
  type AdminCoupon,
  type AdminDashboard,
  type AdminInventoryItem,
  type AdminRefund,
  type ApiCategory,
  type ApiOrder,
};

export const STAFF_ROLE_LIST = [
  "admin",
  "super_admin",
  "product_manager",
  "inventory_manager",
  "order_manager",
  "customer_support",
  "finance_manager",
] as const;

export function hasStaffRole(roles: string[] | undefined): boolean {
  if (!roles) return false;
  return roles.some((r) => (STAFF_ROLE_LIST as readonly string[]).includes(r));
}

export function defaultAdminRoute(roles: string[] | undefined): string {
  if (!roles || !roles.length) return "/admin/dashboard";
  if (roles.includes("super_admin") || roles.includes("admin")) return "/admin/dashboard";
  if (roles.includes("product_manager")) return "/admin/products";
  if (roles.includes("inventory_manager")) return "/admin/inventory";
  if (roles.includes("order_manager")) return "/admin/orders";
  if (roles.includes("customer_support")) return "/admin/customers";
  if (roles.includes("finance_manager")) return "/admin/payments";
  return "/admin/dashboard";
}

export function resolveRedirectForUser(
  user: { roles?: string[] },
  intendedPath?: string | null,
): string {
  const target = intendedPath && intendedPath.startsWith("/") ? intendedPath : "";
  if (hasStaffRole(user.roles)) {
    if (target.startsWith("/admin") && target !== "/admin/login") return target;
    return defaultAdminRoute(user.roles);
  }
  if (target && !target.startsWith("/admin") && target !== "/login" && target !== "/register") {
    return target;
  }
  return "/account";
}

export type AdminAnalyticsResponse = {
  period: string;
  overview: {
    total_revenue: number;
    net_revenue: number;
    refunded_total: number;
    order_count: number;
    average_order_value: number;
    total_products: number;
    low_stock_products: number;
    pending_refund_requests: number;
    cancelled_orders: number;
    processing_orders: number;
    delivered_orders: number;
  };
  sales_series: Array<{ date: string; revenue: number; orders: number }>;
  orders_by_status: Record<string, number>;
  top_products: Array<{ name: string; units: number; revenue: number }>;
  customer_metrics: {
    total_customers: number;
    new_customers: number;
    verified_customers: number;
    repeat_customers: number;
  };
  payment_summary: {
    captured: number;
    failed: number;
    pending: number;
    cod_orders: number;
  };
};

export type PriceHistoryEntry = {
  id: string;
  product_id: string;
  product_name: string | null;
  previous_original_price: string | number;
  new_original_price: string | number;
  previous_selling_price: string | number;
  new_selling_price: string | number;
  reason: string | null;
  admin_user_id: string | null;
  admin_email: string | null;
  created_at: string;
};

export type AdminStudioMediaItem = {
  id: string;
  product_id: string;
  product_name: string;
  product_slug: string;
  media_type: "image" | "video";
  url: string;
  poster_url: string | null;
  alt_text: string;
  position: number;
};

export type AdminCustomerSummary = {
  id: string;
  full_name: string;
  email: string;
  phone: string | null;
  is_active: boolean;
  is_verified: boolean;
  is_mobile_verified: boolean;
  suspended_reason: string | null;
  roles: string[];
  total_orders: number;
  total_spent: string | number;
  last_order_at: string | null;
  created_at: string;
};

export type AdminCustomerDetail = {
  profile: {
    id: string;
    full_name: string;
    email: string;
    phone: string | null;
    is_active: boolean;
    is_verified: boolean;
    is_mobile_verified: boolean;
    email_verified_at: string | null;
    mobile_verified_at: string | null;
    suspended_reason: string | null;
    roles: string[];
    created_at: string;
  };
  addresses: Array<{
    id: string;
    full_name: string;
    phone: string;
    line1: string;
    line2: string | null;
    city: string;
    state: string;
    postal_code: string;
    country: string;
    is_default: boolean;
  }>;
  orders: ApiOrder[];
  notes: Array<{
    id: string;
    user_id: string;
    author_admin_id: string | null;
    note: string;
    created_at: string;
  }>;
};

export type AdminPaymentItem = {
  id: string;
  order_id: string;
  order_number: string;
  customer_name: string;
  customer_email: string;
  provider: string;
  provider_order_id: string | null;
  provider_payment_id: string | null;
  amount: number;
  currency: string;
  status: string;
  verified_at: string | null;
  failure_reason: string | null;
  created_at: string;
};

export type AdminShipmentItem = {
  id: string;
  order_id: string;
  order_number: string;
  recipient: string;
  postal_code: string;
  provider: string;
  courier_name: string | null;
  tracking_number: string | null;
  status: string;
  estimated_delivery_at: string | null;
  created_at: string;
};

export type AdminReviewItem = {
  id: string;
  product_slug: string;
  product_name: string;
  author_name: string;
  author_email: string;
  rating: number;
  title: string | null;
  body: string;
  is_verified_purchase: boolean;
  is_approved: boolean;
  admin_reply: string | null;
  created_at: string;
};

export type HomepageBlock = {
  id: string;
  section_key: string;
  eyebrow: string | null;
  title: string;
  subtitle: string | null;
  cta_label: string | null;
  cta_url: string | null;
  media_url: string | null;
  media_type: "image" | "video";
  display_order: number;
  is_published: boolean;
  updated_at: string;
};

export type AdminNotificationItem = {
  id: string;
  category: string;
  title: string;
  message: string;
  resource_id: string | null;
  is_read: boolean;
  created_at: string;
};

export type StoreSettingItem = {
  id: string;
  key: string;
  value: string;
  category: string;
  description: string | null;
  updated_at: string;
};

export type AdminAuditLogItem = {
  id: string;
  admin_user_id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: string | null;
  created_at: string;
};

export type ApiCollection = {
  id: string;
  name: string;
  slug: string;
  kicker: string | null;
  description: string | null;
  image_url: string | null;
};

export function fetchCollections(): Promise<ApiCollection[]> {
  return apiRequest<ApiCollection[]>("/collections");
}

export function fetchAdminAnalytics(period = "30d") {
  return apiRequest<AdminAnalyticsResponse>(
    `/admin/analytics?period=${encodeURIComponent(period)}`,
  );
}

export function duplicateAdminProduct(productId: string) {
  return apiRequest(`/admin/products/${productId}/duplicate`, { method: "POST" });
}

export function fetchPriceHistory(productId?: string) {
  const q = productId ? `?product_id=${encodeURIComponent(productId)}` : "";
  return apiRequest<PriceHistoryEntry[]>(`/admin/price-history${q}`);
}

export function updateProductPrice(
  productId: string,
  payload: { original_price: number; selling_price: number; reason: string },
) {
  return apiRequest(`/admin/products/${productId}/price`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function bulkAdjustPrices(payload: {
  product_ids: string[];
  adjustment_type: "percent_discount" | "fixed_discount" | "percent_increase";
  value: number;
  reason: string;
}) {
  return apiRequest(`/admin/pricing/bulk`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchAllProductImages() {
  return apiRequest<AdminStudioMediaItem[]>("/admin/product-images");
}

export function setPrimaryProductImage(mediaId: string) {
  return apiRequest(`/admin/product-images/${mediaId}/set-primary`, { method: "POST" });
}

export function reorderProductImages(productId: string, mediaIds: string[]) {
  return apiRequest(`/admin/products/${productId}/images/reorder`, {
    method: "PUT",
    body: JSON.stringify(mediaIds),
  });
}

export function createAdminCategory(payload: {
  name: string;
  slug: string;
  description?: string;
  tax_rate: number;
  is_active: boolean;
}) {
  return apiRequest<ApiCategory>("/admin/categories", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateAdminCategory(
  id: string,
  payload: {
    name: string;
    slug: string;
    description?: string;
    tax_rate: number;
    is_active: boolean;
  },
) {
  return apiRequest<ApiCategory>(`/admin/categories/${id}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function deleteAdminCategory(id: string) {
  return apiRequest<void>(`/admin/categories/${id}`, { method: "DELETE" });
}

export function createAdminCollection(payload: {
  name: string;
  slug: string;
  kicker?: string;
  description?: string;
  image_url?: string;
  is_active: boolean;
}) {
  return apiRequest("/admin/collections", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateAdminCollection(
  id: string,
  payload: {
    name: string;
    slug: string;
    kicker?: string;
    description?: string;
    image_url?: string;
    is_active: boolean;
  },
) {
  return apiRequest(`/admin/collections/${id}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function deleteAdminCollection(id: string) {
  return apiRequest<void>(`/admin/collections/${id}`, { method: "DELETE" });
}

export function fetchInventoryMovements() {
  return apiRequest<
    Array<{
      id: string;
      variant_id: string;
      change_amount: number;
      reason: string;
      reference_id: string | null;
      actor_user_id: string | null;
      created_at: string;
    }>
  >("/admin/inventory/movements");
}

export function fetchAdminOrderDetail(orderNumber: string) {
  return apiRequest<ApiOrder>(`/admin/orders/${encodeURIComponent(orderNumber)}`);
}

export function fetchAdminCustomersSummary(q = "", verified?: boolean) {
  const params = new URLSearchParams();
  if (q.trim()) params.set("q", q.trim());
  if (verified !== undefined) params.set("verified", String(verified));
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return apiRequest<AdminCustomerSummary[]>(`/admin/customers/summary${suffix}`);
}

export function fetchAdminCustomerDetail(userId: string) {
  return apiRequest<AdminCustomerDetail>(`/admin/customers/${userId}`);
}

export function updateCustomerStatus(userId: string, is_active: boolean, reason?: string) {
  return apiRequest(`/admin/customers/${userId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ is_active, reason }),
  });
}

export function addCustomerNote(userId: string, note: string) {
  return apiRequest(`/admin/customers/${userId}/notes`, {
    method: "POST",
    body: JSON.stringify({ note }),
  });
}

export function fetchAdminPayments(status?: string) {
  const q = status ? `?status=${encodeURIComponent(status)}` : "";
  return apiRequest<AdminPaymentItem[]>(`/admin/payments${q}`);
}

export function fetchAdminWebhooks() {
  return apiRequest<
    Array<{
      id: string;
      provider: string;
      event_id: string;
      event_type: string;
      payload_hash: string;
      processed_at: string;
    }>
  >("/admin/payments/webhooks");
}

export function fetchAdminShipments() {
  return apiRequest<AdminShipmentItem[]>("/admin/shipments");
}

export function fetchAdminReviews(approved?: boolean) {
  const q = approved !== undefined ? `?approved=${approved}` : "";
  return apiRequest<AdminReviewItem[]>(`/admin/reviews${q}`);
}

export function moderateAdminReview(
  reviewId: string,
  payload: { is_approved?: boolean; admin_reply?: string },
) {
  return apiRequest<AdminReviewItem>(`/admin/reviews/${reviewId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteAdminReview(reviewId: string) {
  return apiRequest<void>(`/admin/reviews/${reviewId}`, { method: "DELETE" });
}

export function fetchAdminHomepageBlocks() {
  return apiRequest<HomepageBlock[]>("/admin/homepage");
}

export function upsertAdminHomepageBlock(
  sectionKey: string,
  payload: Omit<HomepageBlock, "id" | "updated_at">,
) {
  return apiRequest<HomepageBlock>(`/admin/homepage/${encodeURIComponent(sectionKey)}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function deleteAdminHomepageBlock(sectionKey: string) {
  return apiRequest<void>(`/admin/homepage/${encodeURIComponent(sectionKey)}`, {
    method: "DELETE",
  });
}

export function fetchAdminNotifications() {
  return apiRequest<{ unread_count: number; items: AdminNotificationItem[] }>(
    "/admin/notifications",
  );
}

export function markAdminNotificationRead(id: string) {
  return apiRequest(`/admin/notifications/${id}/read`, { method: "POST" });
}

export function markAllAdminNotificationsRead() {
  return apiRequest("/admin/notifications/read-all", { method: "POST" });
}

export function fetchAdminReport(reportType: string, period = "30d") {
  return apiRequest<{
    report_type: string;
    period: string;
    columns: string[];
    rows: Array<Array<string | number | boolean | null>>;
    total_rows: number;
  }>(
    `/admin/reports?report_type=${encodeURIComponent(reportType)}&period=${encodeURIComponent(period)}`,
  );
}

export function fetchAdminStaff() {
  return apiRequest<
    Array<{
      id: string;
      full_name: string;
      email: string;
      phone: string | null;
      is_verified: boolean;
      roles: string[];
      created_at: string;
    }>
  >("/admin/staff");
}

export function createAdminStaff(payload: {
  full_name: string;
  email: string;
  phone: string;
  password: string;
  roles: string[];
}) {
  return apiRequest("/admin/staff", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateAdminStaffRoles(userId: string, roles: string[]) {
  return apiRequest(`/admin/staff/${userId}/roles`, {
    method: "PATCH",
    body: JSON.stringify({ roles }),
  });
}

export function fetchAdminSettings() {
  return apiRequest<{
    settings: StoreSettingItem[];
    integrations: {
      razorpay_configured: boolean;
      cloudinary_configured: boolean;
      resend_configured: boolean;
      shiprocket_configured: boolean;
      google_maps_configured: boolean;
      redis_configured: boolean;
    };
  }>("/admin/settings");
}

export function updateAdminSetting(
  key: string,
  payload: { value: string; category?: string; description?: string },
) {
  return apiRequest<StoreSettingItem>(`/admin/settings/${encodeURIComponent(key)}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function fetchAdminAuditLogs(limit = 100) {
  return apiRequest<AdminAuditLogItem[]>(`/admin/audit-logs?limit=${limit}`);
}
