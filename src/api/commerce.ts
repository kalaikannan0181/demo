import { apiRequest } from "./client";
import {
  products as fallbackProducts,
  type Product,
  type ProductMediaView,
  type ProductVariantView,
} from "../data/catalog";

export type ApiCategory = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  tax_rate?: string | number;
};

export type ApiProduct = {
  id: string;
  name: string;
  slug: string;
  brand: string;
  description: string;
  original_price: string | number;
  selling_price: string | number;
  is_featured: boolean;
  is_new_arrival: boolean;
  is_best_seller: boolean;
  category: ApiCategory;
  images: Array<{
    id: string;
    media_type?: "image" | "video";
    url: string;
    poster_url?: string | null;
    alt_text: string;
    position: number;
  }>;
  variants: Array<{
    id: string;
    sku: string;
    size: string;
    colour: string;
    colour_hex: string | null;
    price_override: string | number | null;
    available_quantity: number;
  }>;
};

export type ApiProductList = {
  items: ApiProduct[];
  page: number;
  page_size: number;
  total: number;
  pages: number;
};

export type ApiCartItem = {
  id: string;
  variant_id: string;
  product_id: string;
  product_slug: string;
  product_name: string;
  category_name: string;
  image_url: string;
  sku: string;
  size: string;
  colour: string;
  unit_price: string | number;
  original_price: string | number;
  quantity: number;
  line_total: string | number;
  available_quantity: number;
};

export type ApiCart = {
  id: string;
  items: ApiCartItem[];
  item_count: number;
  subtotal: string | number;
  tax_total: string | number;
  shipping_total: string | number;
  grand_total: string | number;
};

export type ApiWishlist = {
  id: string;
  items: Array<{
    id: string;
    product: ApiProduct;
    created_at: string;
  }>;
};

export type CouponValidation = {
  valid: boolean;
  code: string;
  discount_amount: string | number;
  message: string;
};

export type ApiOrderItem = {
  id: string;
  product_id: string;
  variant_id: string;
  product_name: string;
  sku: string;
  size: string;
  colour: string;
  unit_price: string | number;
  quantity: number;
  line_total: string | number;
  image_url?: string | null;
};

export type ApiOrder = {
  id: string;
  order_number: string;
  status: string;
  payment_status: string;
  payment_method: string;
  subtotal: string | number;
  discount_total: string | number;
  tax_total: string | number;
  shipping_total: string | number;
  grand_total: string | number;
  created_at: string;
  items: ApiOrderItem[];
  payment?: {
    id: string;
    provider: string;
    provider_order_id: string | null;
    provider_payment_id: string | null;
    amount: string | number;
    currency: string;
    status: string;
    verified_at: string | null;
  } | null;
  shipment?: {
    id: string;
    provider: string;
    tracking_number: string | null;
    courier_name: string | null;
    status: string;
    estimated_delivery_at: string | null;
  } | null;
  customer?: {
    id: string;
    full_name: string;
    email: string;
    phone: string | null;
    is_verified: boolean;
    is_mobile_verified: boolean;
  } | null;
  shipping_address?: {
    full_name: string;
    phone: string;
    line1: string;
    line2?: string | null;
    city: string;
    state: string;
    postal_code: string;
    country: string;
  } | null;
  refund_amount?: string | number;
};

export type ProductReviewsSummary = {
  product_slug: string;
  average_rating: number;
  total_reviews: number;
  reviews: Array<{
    id: string;
    author_name: string;
    rating: number;
    title: string | null;
    body: string;
    is_verified_purchase: boolean;
    created_at: string;
  }>;
};

export type AdminDashboard = {
  active_products: number;
  total_customers: number;
  low_stock_variants: number;
  total_orders: number;
  pending_orders: number;
  delivered_orders: number;
  paid_revenue: string | number;
  total_refunds: string | number;
};

export type AdminInventoryItem = {
  variant_id: string;
  sku: string;
  product_name: string;
  size: string;
  colour: string;
  quantity: number;
  reserved_quantity: number;
  available_quantity: number;
  low_stock_threshold: number;
};

export function mapApiProduct(api: ApiProduct): Product {
  const localMatch = fallbackProducts.find((item) => item.slug === api.slug);
  const media: ProductMediaView[] = api.images.map((img) => ({
    id: img.id,
    mediaType: img.media_type === "video" ? "video" : "image",
    url: img.url,
    posterUrl: img.poster_url || null,
    altText: img.alt_text,
    position: img.position,
  }));
  const primaryImage =
    media.find((m) => m.mediaType === "image")?.url ||
    media[0]?.posterUrl ||
    localMatch?.image ||
    "";
  const primaryVideo = media.find((m) => m.mediaType === "video")?.url || undefined;

  const variants: ProductVariantView[] = api.variants.map((v) => ({
    id: v.id,
    sku: v.sku,
    size: v.size,
    colour: v.colour,
    colourHex: v.colour_hex,
    priceOverride: v.price_override !== null ? Number(v.price_override) : null,
    availableQuantity: v.available_quantity,
  }));
  const sizes = variants.length
    ? Array.from(new Set(variants.map((v) => v.size)))
    : localMatch?.sizes || ["5.5m + Blouse"];
  const colours = variants.length
    ? Array.from(new Set(variants.map((v) => v.colour)))
    : localMatch?.colours || ["Signature"];
  return {
    id: api.slug,
    backendId: api.id,
    slug: api.slug,
    name: api.name,
    category: api.category.name,
    categorySlug: api.category.slug,
    price: Number(api.selling_price),
    originalPrice: Number(api.original_price),
    image: primaryImage,
    video: primaryVideo,
    media,
    alt: media[0]?.altText || api.name,
    description: api.description,
    weave: localMatch?.weave || api.category.name,
    sizes,
    colours,
    badge: api.is_best_seller
      ? "Best seller"
      : api.is_new_arrival
        ? localMatch?.badge || "New season"
        : undefined,
    variants,
  };
}

export async function fetchCategories(): Promise<ApiCategory[]> {
  return apiRequest<ApiCategory[]>("/categories");
}

export async function fetchProducts(params: {
  search?: string;
  category?: string;
  sort?: string;
}): Promise<Product[]> {
  const query = new URLSearchParams();
  query.set("page_size", "100");
  if (params.search) query.set("search", params.search);
  if (params.category) query.set("category", params.category);
  if (params.sort) query.set("sort", params.sort);
  const qs = query.toString();
  const res = await apiRequest<ApiProductList>(`/products${qs ? `?${qs}` : ""}`);
  return res.items.map(mapApiProduct);
}

export async function fetchProductBySlug(slug: string): Promise<Product> {
  const res = await apiRequest<ApiProduct>(`/products/${slug}`);
  return mapApiProduct(res);
}

export async function fetchServerCart(): Promise<ApiCart> {
  return apiRequest<ApiCart>("/cart");
}

export async function addServerCartItem(variantId: string, quantity = 1): Promise<ApiCart> {
  return apiRequest<ApiCart>("/cart/items", {
    method: "POST",
    body: JSON.stringify({ variant_id: variantId, quantity }),
  });
}

export async function updateServerCartItem(itemId: string, quantity: number): Promise<ApiCart> {
  return apiRequest<ApiCart>(`/cart/items/${itemId}`, {
    method: "PATCH",
    body: JSON.stringify({ quantity }),
  });
}

export async function removeServerCartItem(itemId: string): Promise<ApiCart> {
  return apiRequest<ApiCart>(`/cart/items/${itemId}`, { method: "DELETE" });
}

export async function mergeServerCart(
  items: Array<{ variant_id: string; quantity: number }>,
): Promise<ApiCart> {
  return apiRequest<ApiCart>("/cart/merge", {
    method: "POST",
    body: JSON.stringify({ items }),
  });
}

export async function fetchServerWishlist(): Promise<ApiWishlist> {
  return apiRequest<ApiWishlist>("/wishlist");
}

export async function addServerWishlistItem(productSlug: string): Promise<ApiWishlist> {
  return apiRequest<ApiWishlist>("/wishlist", {
    method: "POST",
    body: JSON.stringify({ product_slug: productSlug }),
  });
}

export async function removeServerWishlistItem(productSlug: string): Promise<ApiWishlist> {
  return apiRequest<ApiWishlist>(`/wishlist/${productSlug}`, { method: "DELETE" });
}

export async function validateCouponCode(
  code: string,
  subtotal: number,
): Promise<CouponValidation> {
  return apiRequest<CouponValidation>("/coupons/validate", {
    method: "POST",
    body: JSON.stringify({ code, subtotal }),
  });
}

export async function submitCheckout(payload: {
  address_id?: string;
  shipping_address?: {
    full_name: string;
    phone: string;
    line1: string;
    line2?: string;
    landmark?: string;
    city: string;
    state: string;
    postal_code: string;
    is_default?: boolean;
  };
  coupon_code?: string;
  payment_method: "razorpay_test" | "upi" | "cod";
  idempotency_key: string;
}): Promise<ApiOrder> {
  return apiRequest<ApiOrder>("/checkout", {
    method: "POST",
    headers: { "Idempotency-Key": payload.idempotency_key },
    body: JSON.stringify(payload),
  });
}

export type CheckoutPreview = {
  subtotal: string;
  discount_total: string;
  tax_total: string;
  shipping_total: string;
  grand_total: string;
  coupon_valid: boolean;
  coupon_code: string | null;
  coupon_message: string | null;
};

export type RazorpayCreateOrderResponse = {
  order_number: string;
  razorpay_order_id: string;
  amount: number;
  currency: string;
  key_id: string;
  mode: "live_api" | "razorpay" | "test_simulation";
};

export async function previewCheckout(couponCode?: string): Promise<CheckoutPreview> {
  return apiRequest<CheckoutPreview>("/checkout/preview", {
    method: "POST",
    body: JSON.stringify({ coupon_code: couponCode || null }),
  });
}

export async function createRazorpayOrder(
  orderNumber: string,
): Promise<RazorpayCreateOrderResponse> {
  return apiRequest<RazorpayCreateOrderResponse>("/payments/razorpay/create-order", {
    method: "POST",
    body: JSON.stringify({ order_number: orderNumber }),
  });
}

export async function verifyRazorpayPayment(
  orderNumber: string,
  payload: {
    provider_order_id?: string;
    provider_payment_id?: string;
    provider_signature?: string;
  },
): Promise<ApiOrder> {
  return apiRequest<ApiOrder>(
    `/payments/razorpay/verify?order_number=${encodeURIComponent(orderNumber)}`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
}

export async function verifyOrderPayment(orderNumber: string): Promise<ApiOrder> {
  return apiRequest<ApiOrder>(`/orders/${orderNumber}/pay/verify`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export async function failOrderPayment(orderNumber: string, reason: string): Promise<ApiOrder> {
  return apiRequest<ApiOrder>(`/orders/${orderNumber}/pay/fail`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function fetchOrders(): Promise<ApiOrder[]> {
  return apiRequest<ApiOrder[]>("/account/orders");
}

export async function cancelOrder(orderNumber: string): Promise<ApiOrder> {
  return apiRequest<ApiOrder>(`/account/orders/${orderNumber}/cancel`, { method: "POST" });
}

export async function requestOrderReturn(orderNumber: string): Promise<ApiOrder> {
  return apiRequest<ApiOrder>(`/account/orders/${orderNumber}/return`, { method: "POST" });
}

export async function requestOrderRefund(orderNumber: string, reason: string) {
  return apiRequest(`/account/orders/${orderNumber}/refund-request`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function fetchProductReviews(slug: string): Promise<ProductReviewsSummary> {
  return apiRequest<ProductReviewsSummary>(`/products/${slug}/reviews`);
}

export async function submitProductReview(
  slug: string,
  payload: { rating: number; title?: string; body: string },
): Promise<ProductReviewsSummary["reviews"][number]> {
  return apiRequest<ProductReviewsSummary["reviews"][number]>(`/products/${slug}/reviews`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// --- Admin APIs ---

export async function fetchAdminDashboard(): Promise<AdminDashboard> {
  return apiRequest<AdminDashboard>("/admin/dashboard");
}

export async function fetchAdminProducts(): Promise<Product[]> {
  const res = await apiRequest<ApiProduct[]>("/admin/products");
  return res.map(mapApiProduct);
}

export async function fetchAdminInventory(): Promise<AdminInventoryItem[]> {
  return apiRequest<AdminInventoryItem[]>("/admin/inventory");
}

export async function updateAdminInventory(
  variantId: string,
  quantity: number,
  reason = "admin_adjustment",
): Promise<void> {
  await apiRequest(`/admin/inventory/${variantId}`, {
    method: "PATCH",
    body: JSON.stringify({ quantity, reason }),
  });
}

export async function fetchAdminOrders(): Promise<ApiOrder[]> {
  return apiRequest<ApiOrder[]>("/admin/orders");
}

export async function updateAdminOrder(
  orderNumber: string,
  payload: {
    status?: string;
    payment_status?: string;
    courier_name?: string;
    tracking_number?: string;
  },
): Promise<ApiOrder> {
  return apiRequest<ApiOrder>(`/admin/orders/${orderNumber}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function addAdminProductMedia(
  productId: string,
  payload: {
    media_type: "image" | "video";
    url: string;
    poster_url?: string;
    alt_text: string;
    position: number;
  },
) {
  return apiRequest(`/admin/products/${productId}/media`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function uploadAdminProductMedia(
  productId: string,
  file: File,
  altText: string,
  position = 0,
  posterUrl?: string,
) {
  const csrf = document.cookie
    .split("; ")
    .find((item) => item.startsWith("vael_csrf="))
    ?.split("=")
    .slice(1)
    .join("=");
  const formData = new FormData();
  formData.append("file", file);
  formData.append("alt_text", altText);
  formData.append("position", String(position));
  if (posterUrl) formData.append("poster_url", posterUrl);

  const response = await fetch(`/api/v1/admin/products/${productId}/media/upload`, {
    method: "POST",
    credentials: "include",
    headers: csrf ? { "X-CSRF-Token": decodeURIComponent(csrf) } : {},
    body: formData,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail || "Media upload failed");
  }
  return response.json();
}

export async function updateAdminMedia(
  mediaId: string,
  payload: {
    media_type?: "image" | "video";
    url?: string;
    poster_url?: string | null;
    alt_text?: string;
    position?: number;
  },
) {
  return apiRequest(`/admin/media/${mediaId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteAdminMedia(mediaId: string): Promise<void> {
  await apiRequest(`/admin/media/${mediaId}`, { method: "DELETE" });
}

export type AdminCoupon = {
  id: string;
  code: string;
  discount_type: "percent" | "flat";
  discount_value: string | number;
  minimum_order_value: string | number;
  maximum_discount: string | number | null;
  usage_limit: number | null;
  usage_count: number;
  is_active: boolean;
};

export type AdminRefund = {
  id: string;
  payment_id: string;
  provider_refund_id: string | null;
  amount: string | number;
  reason: string;
  status: string;
  created_at: string;
};

export async function createAdminProduct(payload: {
  category_slug: string;
  name: string;
  slug: string;
  description: string;
  original_price: number;
  selling_price: number;
  image_url: string;
  image_alt: string;
  video_url?: string;
  is_featured?: boolean;
  is_new_arrival?: boolean;
  is_best_seller?: boolean;
  variants: Array<{
    sku: string;
    size: string;
    colour: string;
    price_override?: number | null;
    quantity: number;
  }>;
}): Promise<Product> {
  const res = await apiRequest<ApiProduct>("/admin/products", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return mapApiProduct(res);
}

export async function updateAdminProduct(
  productId: string,
  payload: {
    category_slug?: string;
    name?: string;
    description?: string;
    original_price?: number;
    selling_price?: number;
    status?: "active" | "draft" | "archived";
    is_featured?: boolean;
    is_new_arrival?: boolean;
    is_best_seller?: boolean;
  },
): Promise<Product> {
  const res = await apiRequest<ApiProduct>(`/admin/products/${productId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
  return mapApiProduct(res);
}

export async function archiveAdminProduct(productId: string): Promise<void> {
  await apiRequest(`/admin/products/${productId}`, { method: "DELETE" });
}

export async function addAdminVariant(
  productId: string,
  payload: {
    sku: string;
    size: string;
    colour: string;
    colour_hex?: string;
    price_override?: number | null;
    quantity: number;
  },
) {
  return apiRequest(`/admin/products/${productId}/variants`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateAdminVariant(
  variantId: string,
  payload: {
    sku?: string;
    size?: string;
    colour?: string;
    price_override?: number | null;
    clear_price_override?: boolean;
    quantity?: number;
    is_active?: boolean;
  },
) {
  return apiRequest(`/admin/variants/${variantId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteAdminVariant(variantId: string): Promise<void> {
  await apiRequest(`/admin/variants/${variantId}`, { method: "DELETE" });
}

export async function fetchAdminCoupons(): Promise<AdminCoupon[]> {
  return apiRequest<AdminCoupon[]>("/admin/coupons");
}

export async function createAdminCoupon(payload: {
  code: string;
  discount_type: "percent" | "flat";
  discount_value: number;
  minimum_order_value: number;
  maximum_discount?: number | null;
}): Promise<AdminCoupon> {
  return apiRequest<AdminCoupon>("/admin/coupons", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function deactivateAdminCoupon(couponId: string): Promise<void> {
  await apiRequest(`/admin/coupons/${couponId}`, { method: "DELETE" });
}

export async function fetchAdminRefunds(): Promise<AdminRefund[]> {
  return apiRequest<AdminRefund[]>("/admin/refunds");
}

export async function updateAdminRefund(
  refundId: string,
  status: "approved" | "rejected",
): Promise<AdminRefund> {
  return apiRequest<AdminRefund>(`/admin/refunds/${refundId}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

export async function processAdminRefund(refundId: string): Promise<AdminRefund> {
  return apiRequest<AdminRefund>(`/admin/refunds/${refundId}/process`, { method: "POST" });
}
