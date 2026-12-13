import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, CheckCircle2, RotateCcw, ShieldCheck, Tag } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router";
import { z } from "zod";
import { ApiError, apiRequest } from "../api/client";
import {
  previewCheckout,
  submitCheckout,
  validateCouponCode,
  type ApiOrder,
} from "../api/commerce";
import { processRazorpayForOrder } from "../api/razorpay";
import { AuthModal } from "../components/AuthModal";
import { formatPrice } from "../data/catalog";
import { useAuth } from "../state/auth";
import { useShop } from "../state/shopContext";

type Address = {
  id: string;
  full_name: string;
  phone: string;
  line1: string;
  line2?: string;
  landmark?: string;
  city: string;
  state: string;
  postal_code: string;
  is_default: boolean;
};

const addressSchema = z.object({
  full_name: z.string().min(2, "Enter recipient name"),
  phone: z.string().min(10, "Enter a valid mobile number"),
  line1: z.string().min(3, "Enter house / building details"),
  line2: z.string().optional(),
  landmark: z.string().optional(),
  city: z.string().min(2, "Enter city"),
  state: z.string().min(2, "Enter state"),
  postal_code: z.string().regex(/^\d{6}$/, "Enter a 6-digit PIN code"),
});

export function CheckoutPage() {
  const { user } = useAuth();
  const { cart, subtotal, taxTotal, shippingTotal, grandTotal, refreshCart } = useShop();
  const queryClient = useQueryClient();

  const [selectedAddressId, setSelectedAddressId] = useState<string>("");
  const [useNewAddress, setUseNewAddress] = useState(false);
  const [couponInput, setCouponInput] = useState("");
  const [appliedCoupon, setAppliedCoupon] = useState<{
    code: string;
    discount: number;
    msg: string;
  } | null>(null);
  const [couponMessage, setCouponMessage] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<"razorpay_test" | "upi" | "cod">(
    "razorpay_test",
  );
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [pendingOrder, setPendingOrder] = useState<ApiOrder | null>(null);
  const [completedOrder, setCompletedOrder] = useState<ApiOrder | null>(null);
  const [authOpen, setAuthOpen] = useState(true);
  const [idempotencyKey] = useState(() => `chk_${crypto.randomUUID()}`);

  const addressesQuery = useQuery({
    queryKey: ["addresses"],
    queryFn: () => apiRequest<Address[]>("/account/addresses"),
    enabled: Boolean(user),
    retry: false,
  });

  const previewQuery = useQuery({
    queryKey: ["checkout-preview", user?.id, appliedCoupon?.code || "", cart.length, subtotal],
    queryFn: () => previewCheckout(appliedCoupon?.code),
    enabled: Boolean(user && cart.length > 0),
    retry: false,
  });

  const addresses = addressesQuery.data || [];
  const effectiveAddressId =
    selectedAddressId || addresses.find((a) => a.is_default)?.id || addresses[0]?.id || "";

  const addressForm = useForm({
    resolver: zodResolver(addressSchema),
    defaultValues: {
      full_name: user?.full_name || "",
      phone: user?.phone || "",
      line1: "",
      line2: "",
      landmark: "",
      city: "",
      state: "",
      postal_code: "",
    },
  });

  if (!user) {
    return (
      <div className="simple-page">
        <p className="eyebrow">CHECKOUT</p>
        <h1>Sign in to complete your order.</h1>
        <p>
          Your shopping bag is preserved. Sign in or create a private client account to confirm
          delivery and payment.
        </p>
        <div style={{ display: "flex", gap: "14px", flexWrap: "wrap" }}>
          <button type="button" className="button dark" onClick={() => setAuthOpen(true)}>
            Sign in / Create account <ArrowUpRight />
          </button>
          <Link className="button text-button" to="/shop">
            Continue shopping
          </Link>
        </div>
        <AuthModal
          open={authOpen}
          onClose={() => setAuthOpen(false)}
          onAuthenticated={() => setAuthOpen(false)}
        />
      </div>
    );
  }

  if (completedOrder) {
    return (
      <div className="simple-page">
        <p className="eyebrow">ORDER CONFIRMED</p>
        <h1>Thank you, {user.full_name.split(" ")[0]}.</h1>
        <div className="order-receipt">
          <div className="receipt-head">
            <CheckCircle2 size={22} />
            <div>
              <strong>Order #{completedOrder.order_number}</strong>
              <p>
                Status: {completedOrder.status.toUpperCase()} · Payment:{" "}
                {completedOrder.payment_status.toUpperCase()} ({completedOrder.payment_method})
              </p>
            </div>
          </div>
          {completedOrder.shipment?.tracking_number && (
            <p className="receipt-track">
              Courier: {completedOrder.shipment.courier_name} · Tracking:{" "}
              <strong>{completedOrder.shipment.tracking_number}</strong>
            </p>
          )}
          <div className="bag-list">
            {completedOrder.items.map((item) => (
              <div key={item.id}>
                <span className="eyebrow">{item.sku}</span>
                <div>
                  <strong>{item.product_name}</strong>
                  <span>
                    {item.size} · {item.colour} · Qty {item.quantity}
                  </span>
                </div>
                <b>{formatPrice(Number(item.line_total))}</b>
              </div>
            ))}
          </div>
          <div className="bag-summary">
            <div>
              <span>Subtotal</span>
              <span>{formatPrice(Number(completedOrder.subtotal))}</span>
            </div>
            {Number(completedOrder.discount_total) > 0 && (
              <div>
                <span>Coupon Discount</span>
                <span>−{formatPrice(Number(completedOrder.discount_total))}</span>
              </div>
            )}
            <div>
              <span>Applicable GST</span>
              <span>{formatPrice(Number(completedOrder.tax_total))}</span>
            </div>
            <div>
              <span>Shipping</span>
              <span>
                {Number(completedOrder.shipping_total) === 0
                  ? "Complimentary"
                  : formatPrice(Number(completedOrder.shipping_total))}
              </span>
            </div>
            <div className="bag-total">
              <span>Total {completedOrder.payment_method === "cod" ? "Payable" : "Paid"}</span>
              <strong>{formatPrice(Number(completedOrder.grand_total))}</strong>
            </div>
          </div>
          <div style={{ display: "flex", gap: "16px", marginTop: "24px", flexWrap: "wrap" }}>
            <Link className="button dark" to="/account/orders">
              Track in My Orders <ArrowUpRight />
            </Link>
            <Link className="button text-button" to="/shop">
              Continue browsing
            </Link>
          </div>
        </div>
      </div>
    );
  }

  if (!cart.length && !pendingOrder) {
    return (
      <div className="simple-page">
        <p className="eyebrow">CHECKOUT</p>
        <h1>Your bag is empty.</h1>
        <Link className="button dark" to="/shop">
          Explore sarees <ArrowUpRight />
        </Link>
      </div>
    );
  }

  const serverSubtotal = previewQuery.data ? Number(previewQuery.data.subtotal) : subtotal;
  const discount = previewQuery.data
    ? Number(previewQuery.data.discount_total)
    : appliedCoupon?.discount || 0;
  const computedTax = previewQuery.data ? Number(previewQuery.data.tax_total) : taxTotal;
  const computedShipping = previewQuery.data
    ? Number(previewQuery.data.shipping_total)
    : shippingTotal;
  const computedGrandTotal = previewQuery.data ? Number(previewQuery.data.grand_total) : grandTotal;

  const handleApplyCoupon = async () => {
    if (!couponInput.trim()) return;
    setCouponMessage("");
    try {
      const res = await validateCouponCode(couponInput, serverSubtotal);
      if (res.valid) {
        setAppliedCoupon({
          code: res.code,
          discount: Number(res.discount_amount),
          msg: res.message,
        });
        setCouponMessage(res.message);
      } else {
        setAppliedCoupon(null);
        setCouponMessage(res.message);
      }
    } catch {
      setCouponMessage("Unable to verify coupon code.");
    }
  };

  const finalizeOnlinePayment = async (order: ApiOrder) => {
    const verified = await processRazorpayForOrder({
      orderNumber: order.order_number,
      customerName: user.full_name,
      customerEmail: user.email,
      customerPhone: user.phone,
    });
    setPendingOrder(null);
    setCompletedOrder(verified);
    await refreshCart();
    await queryClient.invalidateQueries({ queryKey: ["orders"] });
    await queryClient.invalidateQueries({ queryKey: ["addresses"] });
  };

  const handlePlaceOrder = async () => {
    setError("");
    let shippingAddress: z.infer<typeof addressSchema> | undefined;
    if (!pendingOrder && (useNewAddress || !effectiveAddressId)) {
      const valid = await addressForm.trigger();
      if (!valid) return;
      shippingAddress = addressForm.getValues();
    }
    setSubmitting(true);
    try {
      const order =
        pendingOrder ||
        (await submitCheckout({
          address_id: !useNewAddress && effectiveAddressId ? effectiveAddressId : undefined,
          shipping_address: shippingAddress
            ? {
                ...shippingAddress,
                line2: shippingAddress.line2?.trim() || undefined,
                landmark: shippingAddress.landmark?.trim() || undefined,
                is_default: addresses.length === 0,
              }
            : undefined,
          coupon_code: appliedCoupon?.code,
          payment_method: paymentMethod,
          idempotency_key: idempotencyKey,
        }));

      if (paymentMethod !== "cod") {
        setPendingOrder(order);
        await finalizeOnlinePayment(order);
      } else {
        setCompletedOrder(order);
        await refreshCart();
        await queryClient.invalidateQueries({ queryKey: ["orders"] });
        await queryClient.invalidateQueries({ queryKey: ["addresses"] });
      }
    } catch (err) {
      setError(
        err instanceof ApiError || err instanceof Error
          ? err.message
          : "Could not complete checkout.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  const addrErrors = addressForm.formState.errors;

  return (
    <div className="checkout-page">
      <div className="checkout-main">
        <p className="eyebrow">VAEL CHECKOUT</p>
        <h1>Delivery &amp; payment</h1>

        <section className="checkout-block">
          <h2>01 · Delivery Address</h2>
          {addressesQuery.isLoading ? (
            <p className="reviews-empty">Loading saved addresses…</p>
          ) : addressesQuery.isError ? (
            <p className="form-error">
              Could not load saved addresses. Enter a delivery address below.
            </p>
          ) : null}

          {addresses.length > 0 && (
            <div className="address-grid">
              {addresses.map((addr) => (
                <article
                  key={addr.id}
                  onClick={() => {
                    if (pendingOrder) return;
                    setUseNewAddress(false);
                    setSelectedAddressId(addr.id);
                  }}
                  style={{
                    cursor: pendingOrder ? "default" : "pointer",
                    borderColor:
                      !useNewAddress && effectiveAddressId === addr.id
                        ? "var(--wine)"
                        : "var(--line)",
                  }}
                >
                  <div>
                    <strong>
                      {addr.full_name} {addr.is_default ? <small>Default</small> : null}
                    </strong>
                    <p>
                      {addr.line1}
                      {addr.line2 ? `, ${addr.line2}` : ""}
                      {addr.landmark ? ` (${addr.landmark})` : ""}
                      <br />
                      {addr.city}, {addr.state} — {addr.postal_code}
                      <br />
                      {addr.phone}
                    </p>
                  </div>
                </article>
              ))}
            </div>
          )}
          {addresses.length > 0 && !pendingOrder && (
            <button
              type="button"
              className="form-link"
              onClick={() => setUseNewAddress((v) => !v)}
              style={{ border: 0, background: "none", padding: 0, marginBottom: "18px" }}
            >
              {useNewAddress ? "Use a saved address" : "+ Ship to a new address"}
            </button>
          )}
          {(useNewAddress || addresses.length === 0) && !pendingOrder && (
            <div className="account-form">
              <label>
                Recipient name
                <input {...addressForm.register("full_name")} />
                {addrErrors.full_name && (
                  <small className="form-error">{addrErrors.full_name.message}</small>
                )}
              </label>
              <label>
                Mobile number
                <input {...addressForm.register("phone")} />
                {addrErrors.phone && (
                  <small className="form-error">{addrErrors.phone.message}</small>
                )}
              </label>
              <label className="wide">
                House / Building
                <input {...addressForm.register("line1")} />
                {addrErrors.line1 && (
                  <small className="form-error">{addrErrors.line1.message}</small>
                )}
              </label>
              <label>
                Street / Area
                <input {...addressForm.register("line2")} />
              </label>
              <label>
                Landmark (optional)
                <input {...addressForm.register("landmark")} />
              </label>
              <label>
                City
                <input {...addressForm.register("city")} />
                {addrErrors.city && <small className="form-error">{addrErrors.city.message}</small>}
              </label>
              <label>
                State
                <input {...addressForm.register("state")} />
                {addrErrors.state && (
                  <small className="form-error">{addrErrors.state.message}</small>
                )}
              </label>
              <label>
                PIN code
                <input inputMode="numeric" {...addressForm.register("postal_code")} />
                {addrErrors.postal_code && (
                  <small className="form-error">{addrErrors.postal_code.message}</small>
                )}
              </label>
            </div>
          )}
        </section>

        <section className="checkout-block">
          <h2>02 · Payment Method</h2>
          <div className="payment-options">
            <label className={paymentMethod === "razorpay_test" ? "active" : ""}>
              <input
                type="radio"
                name="pay"
                disabled={Boolean(pendingOrder)}
                checked={paymentMethod === "razorpay_test"}
                onChange={() => setPaymentMethod("razorpay_test")}
              />
              <div>
                <strong>Razorpay Cards / Netbanking</strong>
                <small>Verified Test Mode payment gateway</small>
              </div>
            </label>
            <label className={paymentMethod === "upi" ? "active" : ""}>
              <input
                type="radio"
                name="pay"
                disabled={Boolean(pendingOrder)}
                checked={paymentMethod === "upi"}
                onChange={() => setPaymentMethod("upi")}
              />
              <div>
                <strong>Razorpay UPI Instant Pay</strong>
                <small>GPay, PhonePe, BHIM verified gateway</small>
              </div>
            </label>
            <label className={paymentMethod === "cod" ? "active" : ""}>
              <input
                type="radio"
                name="pay"
                disabled={Boolean(pendingOrder)}
                checked={paymentMethod === "cod"}
                onChange={() => setPaymentMethod("cod")}
              />
              <div>
                <strong>Cash on Delivery</strong>
                <small>Pay upon white-glove doorstep arrival</small>
              </div>
            </label>
          </div>
        </section>
      </div>

      <aside className="checkout-summary">
        <p className="eyebrow">ORDER SUMMARY</p>
        <div className="bag-list">
          {cart.map((item) => (
            <div key={item.id}>
              <img src={item.product.image} alt={item.product.alt} />
              <div>
                <strong>{item.product.name}</strong>
                <span>
                  {item.size} · {item.colour || item.product.colours[0]} · Qty {item.quantity}
                </span>
              </div>
              <b>{formatPrice(item.lineTotal)}</b>
            </div>
          ))}
        </div>

        {!pendingOrder && (
          <>
            <div className="coupon-row">
              <Tag size={14} />
              <input
                value={couponInput}
                onChange={(e) => setCouponInput(e.target.value.toUpperCase())}
                placeholder="Promo code (e.g. VAEL10)"
              />
              <button type="button" onClick={() => void handleApplyCoupon()}>
                Apply
              </button>
            </div>
            {couponMessage && (
              <p className={appliedCoupon ? "form-success" : "form-error"}>{couponMessage}</p>
            )}
          </>
        )}

        <div className="bag-summary">
          <div>
            <span>Subtotal</span>
            <span>{formatPrice(serverSubtotal)}</span>
          </div>
          {discount > 0 && (
            <div>
              <span>Coupon ({appliedCoupon?.code})</span>
              <span>−{formatPrice(discount)}</span>
            </div>
          )}
          <div>
            <span>Applicable GST</span>
            <span>{previewQuery.isFetching ? "Calculating…" : formatPrice(computedTax)}</span>
          </div>
          <div>
            <span>Insured Courier</span>
            <span>{computedShipping === 0 ? "Complimentary" : formatPrice(computedShipping)}</span>
          </div>
          <div className="bag-total">
            <span>Grand Total</span>
            <strong>{formatPrice(computedGrandTotal)}</strong>
          </div>
        </div>

        {error && <p className="form-error">{error}</p>}
        {previewQuery.isError && (
          <p className="form-error">
            Unable to connect to the VAEL checkout server to verify pricing and stock. Payment
            submission is disabled until the backend is available.
          </p>
        )}

        {pendingOrder ? (
          <button
            type="button"
            className="button dark full"
            disabled={submitting || previewQuery.isError}
            onClick={() => void handlePlaceOrder()}
          >
            <RotateCcw size={14} />{" "}
            {submitting ? "Verifying payment…" : `Retry Payment (#${pendingOrder.order_number})`}
          </button>
        ) : (
          <button
            type="button"
            className="button dark full"
            disabled={submitting || previewQuery.isError}
            onClick={() => void handlePlaceOrder()}
          >
            {submitting ? "Processing…" : "Place saree order"} <ArrowUpRight />
          </button>
        )}
        <p className="checkout-secure">
          <ShieldCheck size={14} /> Encrypted checkout · Silk Mark authentic guarantee
        </p>
      </aside>
    </div>
  );
}
