import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  LogOut,
  MapPin,
  Package,
  Pencil,
  RotateCcw,
  Shield,
  Star,
  Trash2,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router";
import { z } from "zod";
import { defaultAdminRoute, hasStaffRole } from "../api/admin";
import { ApiError, apiRequest } from "../api/client";
import { cancelOrder, fetchOrders, requestOrderReturn } from "../api/commerce";
import { processRazorpayForOrder } from "../api/razorpay";
import { formatPrice } from "../data/catalog";
import { useAuth, type User } from "../state/auth";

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
  phone: z.string().min(10, "Enter mobile number"),
  line1: z.string().min(3, "Enter house / building"),
  line2: z.string().optional(),
  landmark: z.string().optional(),
  city: z.string().min(2, "Enter city"),
  state: z.string().min(2, "Enter state"),
  postal_code: z.string().regex(/^\d{6}$/, "Enter a six-digit PIN code"),
});

const profileSchema = z.object({ full_name: z.string().min(2), phone: z.string().min(10) });

const securitySchema = z
  .object({
    current_password: z.string().min(1),
    new_password: z
      .string()
      .min(10)
      .regex(/[A-Za-z]/)
      .regex(/\d/),
    confirm_password: z.string(),
  })
  .refine((data) => data.new_password === data.confirm_password, {
    path: ["confirm_password"],
    message: "Passwords do not match",
  });

export function AccountPage() {
  const { user, logout, refreshUser } = useAuth();
  const navigate = useNavigate();
  const client = useQueryClient();
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [editingAddressId, setEditingAddressId] = useState<string | null>(null);

  const addresses = useQuery({
    queryKey: ["addresses"],
    queryFn: () => apiRequest<Address[]>("/account/addresses"),
  });
  const orders = useQuery({
    queryKey: ["orders"],
    queryFn: fetchOrders,
  });

  useEffect(() => {
    if (!user) return;
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${protocol}//${window.location.host}/api/v1/ws/orders`);
    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type?.startsWith("order.")) {
          void orders.refetch();
        }
      } catch {
        // Ignore malformed messages
      }
    };
    return () => ws.close();
  }, [user, orders]);

  const profile = useForm({
    resolver: zodResolver(profileSchema),
    defaultValues: { full_name: user?.full_name || "", phone: user?.phone || "" },
  });

  const address = useForm({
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

  const security = useForm({
    resolver: zodResolver(securitySchema),
    defaultValues: { current_password: "", new_password: "", confirm_password: "" },
  });

  const report = async (task: () => Promise<void>, success: string) => {
    setError("");
    setNotice("");
    try {
      await task();
      setNotice(success);
    } catch (reason) {
      setError(
        reason instanceof ApiError || reason instanceof Error
          ? reason.message
          : "Unable to save your changes",
      );
    }
  };

  const addrErrors = address.formState.errors;

  return (
    <div className="account-page">
      <aside className="account-aside">
        <p className="eyebrow">PRIVATE CLIENT</p>
        <h1>
          Hello,
          <br />
          {user?.full_name.split(" ")[0]}.
        </h1>
        <p>{user?.email}</p>
        {user?.phone && <p className="text-xs opacity-70">{user.phone}</p>}
        {hasStaffRole(user?.roles) && (
          <Link to={defaultAdminRoute(user?.roles)} className="admin-aside-link">
            <Shield size={14} /> Open Admin Studio
          </Link>
        )}
        <button
          onClick={async () => {
            await logout();
            navigate("/");
          }}
        >
          <LogOut /> Sign out
        </button>
      </aside>
      <div className="account-content">
        {(notice || error) && (
          <p className={error ? "form-error account-notice" : "form-success account-notice"}>
            {error || notice}
          </p>
        )}

        <section>
          <div className="account-section-title">
            <span>01</span>
            <div>
              <p className="eyebrow">PROFILE</p>
              <h2>Your details</h2>
            </div>
          </div>
          <form
            className="account-form"
            onSubmit={profile.handleSubmit((data) =>
              report(async () => {
                const next = await apiRequest<User>("/auth/me", {
                  method: "PATCH",
                  body: JSON.stringify(data),
                });
                client.setQueryData(["session"], next);
                await refreshUser();
              }, "Profile updated."),
            )}
          >
            <label>
              Full name
              <input {...profile.register("full_name")} />
            </label>
            <label>
              Mobile number
              <input {...profile.register("phone")} />
            </label>
            <label>
              Email address
              <input value={user?.email} disabled />
            </label>
            <button className="button dark" disabled={profile.formState.isSubmitting}>
              Save profile <ArrowUpRight />
            </button>
          </form>
        </section>

        <section id="addresses">
          <div className="account-section-title">
            <span>02</span>
            <div>
              <p className="eyebrow">DELIVERY</p>
              <h2>Saved addresses</h2>
            </div>
          </div>
          {addresses.isLoading && <p className="reviews-empty">Loading saved addresses…</p>}
          {addresses.isError && <p className="form-error">Unable to load addresses.</p>}
          <div className="address-grid">
            {addresses.data?.map((item) => (
              <article key={item.id}>
                <MapPin />
                <div>
                  <strong>
                    {item.full_name}
                    {item.is_default && <small>Default</small>}
                  </strong>
                  <p>
                    {item.line1}
                    {item.line2 ? `, ${item.line2}` : ""}
                    {item.landmark ? ` (${item.landmark})` : ""}
                    <br />
                    {item.city}, {item.state} {item.postal_code}
                    <br />
                    {item.phone}
                  </p>
                </div>
                <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                  {!item.is_default && (
                    <button
                      type="button"
                      title="Set as default address"
                      aria-label="Set as default address"
                      onClick={() =>
                        report(async () => {
                          await apiRequest(`/account/addresses/${item.id}`, {
                            method: "PUT",
                            body: JSON.stringify({
                              full_name: item.full_name,
                              phone: item.phone,
                              line1: item.line1,
                              line2: item.line2 || undefined,
                              landmark: item.landmark || undefined,
                              city: item.city,
                              state: item.state,
                              postal_code: item.postal_code,
                              is_default: true,
                            }),
                          });
                          await addresses.refetch();
                        }, "Default address updated.")
                      }
                    >
                      <Star size={14} />
                    </button>
                  )}
                  <button
                    type="button"
                    aria-label="Edit address"
                    onClick={() => {
                      setEditingAddressId(item.id);
                      address.reset({
                        full_name: item.full_name,
                        phone: item.phone,
                        line1: item.line1,
                        line2: item.line2 || "",
                        landmark: item.landmark || "",
                        city: item.city,
                        state: item.state,
                        postal_code: item.postal_code,
                      });
                    }}
                  >
                    <Pencil size={14} />
                  </button>
                  <button
                    type="button"
                    aria-label="Delete address"
                    onClick={() =>
                      report(async () => {
                        await apiRequest(`/account/addresses/${item.id}`, { method: "DELETE" });
                        if (editingAddressId === item.id) {
                          setEditingAddressId(null);
                          address.reset();
                        }
                        await addresses.refetch();
                      }, "Address removed.")
                    }
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </article>
            ))}
          </div>

          <form
            className="account-form address-form"
            onSubmit={address.handleSubmit((data) =>
              report(
                async () => {
                  const payload = {
                    ...data,
                    line2: data.line2?.trim() || undefined,
                    landmark: data.landmark?.trim() || undefined,
                  };
                  if (editingAddressId) {
                    const prev = addresses.data?.find((a) => a.id === editingAddressId);
                    await apiRequest(`/account/addresses/${editingAddressId}`, {
                      method: "PUT",
                      body: JSON.stringify({ ...payload, is_default: Boolean(prev?.is_default) }),
                    });
                    setEditingAddressId(null);
                  } else {
                    await apiRequest("/account/addresses", {
                      method: "POST",
                      body: JSON.stringify({ ...payload, is_default: !addresses.data?.length }),
                    });
                  }
                  address.reset({
                    full_name: user?.full_name || "",
                    phone: user?.phone || "",
                    line1: "",
                    line2: "",
                    landmark: "",
                    city: "",
                    state: "",
                    postal_code: "",
                  });
                  await addresses.refetch();
                },
                editingAddressId ? "Address updated." : "Address added.",
              ),
            )}
          >
            <label>
              Recipient name
              <input {...address.register("full_name")} />
              {addrErrors.full_name && (
                <small className="form-error">{addrErrors.full_name.message}</small>
              )}
            </label>
            <label>
              Mobile number
              <input {...address.register("phone")} />
              {addrErrors.phone && <small className="form-error">{addrErrors.phone.message}</small>}
            </label>
            <label className="wide">
              House / Building
              <input {...address.register("line1")} />
              {addrErrors.line1 && <small className="form-error">{addrErrors.line1.message}</small>}
            </label>
            <label>
              Street / Area
              <input {...address.register("line2")} />
            </label>
            <label>
              Landmark (optional)
              <input {...address.register("landmark")} />
            </label>
            <label>
              City
              <input {...address.register("city")} />
              {addrErrors.city && <small className="form-error">{addrErrors.city.message}</small>}
            </label>
            <label>
              State
              <input {...address.register("state")} />
              {addrErrors.state && <small className="form-error">{addrErrors.state.message}</small>}
            </label>
            <label>
              PIN code
              <input inputMode="numeric" {...address.register("postal_code")} />
              {addrErrors.postal_code && (
                <small className="form-error">{addrErrors.postal_code.message}</small>
              )}
            </label>
            <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
              <button className="button dark">
                {editingAddressId ? "Save address changes" : "Add address"} <ArrowUpRight />
              </button>
              {editingAddressId && (
                <button
                  type="button"
                  className="form-link"
                  onClick={() => {
                    setEditingAddressId(null);
                    address.reset();
                  }}
                >
                  Cancel edit
                </button>
              )}
            </div>
          </form>
        </section>

        <section>
          <div className="account-section-title">
            <span>03</span>
            <div>
              <p className="eyebrow">SECURITY</p>
              <h2>Change password</h2>
            </div>
          </div>
          <form
            className="account-form"
            onSubmit={security.handleSubmit((data) =>
              report(async () => {
                await apiRequest("/auth/change-password", {
                  method: "POST",
                  body: JSON.stringify(data),
                });
                client.setQueryData(["session"], null);
                navigate("/login");
              }, "Password changed."),
            )}
          >
            <label>
              Current password
              <input type="password" {...security.register("current_password")} />
            </label>
            <label>
              New password
              <input type="password" {...security.register("new_password")} />
            </label>
            <label>
              Confirm password
              <input type="password" {...security.register("confirm_password")} />
            </label>
            <button className="button dark">
              Update password <ArrowUpRight />
            </button>
          </form>
        </section>

        <section id="orders">
          <div className="account-section-title">
            <span>04</span>
            <div>
              <p className="eyebrow">ATELIER DISPATCH</p>
              <h2>Order history</h2>
            </div>
          </div>
          {orders.isLoading ? (
            <p className="reviews-empty">Loading your saree orders…</p>
          ) : orders.isError ? (
            <p className="form-error">Could not load order history right now.</p>
          ) : orders.data?.length ? (
            <div className="orders-list">
              {orders.data.map((order) => (
                <article className="order-card" key={order.id}>
                  <div className="order-card-head">
                    <div>
                      <p className="eyebrow">
                        <Package size={12} style={{ display: "inline", marginRight: 6 }} />
                        {order.order_number} ·{" "}
                        {new Date(order.created_at).toLocaleDateString("en-IN", {
                          day: "2-digit",
                          month: "short",
                          year: "numeric",
                        })}
                      </p>
                      <strong>{formatPrice(Number(order.grand_total))}</strong>
                      <small style={{ display: "block", fontSize: 11, opacity: 0.72 }}>
                        Payment: {order.payment_method.toUpperCase()} · GST{" "}
                        {formatPrice(Number(order.tax_total))}
                      </small>
                    </div>
                    <div className="order-badges">
                      <span>{order.status}</span>
                      <span>{order.payment_status}</span>
                    </div>
                  </div>
                  <div className="order-card-items" style={{ display: "grid", gap: 8 }}>
                    {order.items.map((item) => (
                      <div key={item.id} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                        {item.image_url && (
                          <img
                            src={item.image_url}
                            alt={item.product_name}
                            style={{
                              width: 40,
                              height: 50,
                              objectFit: "cover",
                              border: "1px solid var(--line)",
                              flexShrink: 0,
                            }}
                          />
                        )}
                        <div style={{ flex: 1 }}>
                          <p style={{ margin: 0, fontWeight: 500 }}>{item.product_name}</p>
                          <small style={{ opacity: 0.72 }}>
                            {item.sku} · {item.size} · {item.colour} × {item.quantity}
                          </small>
                        </div>
                        <b>{formatPrice(Number(item.line_total))}</b>
                      </div>
                    ))}
                  </div>
                  {order.shipping_address && (
                    <small style={{ display: "block", marginTop: 8, opacity: 0.75 }}>
                      Deliver to: {order.shipping_address.full_name}, {order.shipping_address.line1}
                      , {order.shipping_address.city} {order.shipping_address.postal_code}
                    </small>
                  )}
                  {order.shipment?.tracking_number && (
                    <small className="order-tracking">
                      {order.shipment.courier_name} · Tracking: {order.shipment.tracking_number} (
                      {order.shipment.status})
                    </small>
                  )}
                  <div style={{ display: "flex", gap: 14, flexWrap: "wrap", marginTop: 10 }}>
                    {order.payment_method !== "cod" &&
                      order.status === "pending" &&
                      (order.payment_status === "pending" || order.payment_status === "failed") &&
                      user && (
                        <button
                          type="button"
                          className="form-link"
                          style={{ border: 0, background: "none", padding: 0 }}
                          onClick={() =>
                            report(async () => {
                              await processRazorpayForOrder({
                                orderNumber: order.order_number,
                                customerName: user.full_name,
                                customerEmail: user.email,
                                customerPhone: user.phone,
                              });
                              await orders.refetch();
                            }, `Payment verified for ${order.order_number}.`)
                          }
                        >
                          <RotateCcw size={12} style={{ display: "inline", marginRight: 4 }} />
                          Retry Payment
                        </button>
                      )}
                    {(order.status === "pending" || order.status === "confirmed") && (
                      <button
                        type="button"
                        className="form-link"
                        style={{ border: 0, background: "none", padding: 0 }}
                        onClick={() =>
                          report(async () => {
                            await cancelOrder(order.order_number);
                            await orders.refetch();
                          }, `Order ${order.order_number} cancelled.`)
                        }
                      >
                        Cancel order
                      </button>
                    )}
                    {order.status === "delivered" && (
                      <button
                        type="button"
                        className="form-link"
                        style={{ border: 0, background: "none", padding: 0 }}
                        onClick={() =>
                          report(async () => {
                            await requestOrderReturn(order.order_number);
                            await orders.refetch();
                          }, `Return requested for ${order.order_number}.`)
                        }
                      >
                        Request return
                      </button>
                    )}
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <p className="reviews-empty">
              You have no placed saree orders yet. Explore our weaves to begin your trousseau.
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
