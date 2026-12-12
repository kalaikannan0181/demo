import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import {
  addCustomerNote,
  fetchAdminCustomerDetail,
  fetchAdminCustomersSummary,
  fetchAdminOrderDetail,
  fetchAdminOrders,
  fetchAdminPayments,
  fetchAdminRefunds,
  fetchAdminShipments,
  fetchAdminWebhooks,
  processAdminRefund,
  updateAdminOrder,
  updateAdminRefund,
  updateCustomerStatus,
} from "../../api/admin";
import { formatPrice } from "../../data/catalog";

const ORDER_STATUS_STEPS = [
  "pending",
  "confirmed",
  "processing",
  "packed",
  "shipped",
  "out_for_delivery",
  "delivered",
  "cancelled",
  "return_requested",
  "returned",
  "refund_processing",
  "refunded",
];

export function AdminOrdersPage() {
  const [searchParams] = useSearchParams();
  const [statusFilter, setStatusFilter] = useState("all");
  const [search, setSearch] = useState(searchParams.get("q") || "");

  const ordersQuery = useQuery({ queryKey: ["admin-orders"], queryFn: fetchAdminOrders });

  const filtered = (ordersQuery.data || []).filter((o) => {
    if (statusFilter !== "all" && o.status !== statusFilter) return false;
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return o.order_number.toLowerCase().includes(q) || o.payment_status.toLowerCase().includes(q);
  });

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Fulfilment Queue
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Orders</h1>
      </div>

      <div className="bg-white border border-[#D8D2C4] p-4 flex flex-wrap gap-3">
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search VAEL order number..."
          className="flex-1 min-w-[200px] px-3 py-2 bg-[#FAF8F4] border border-[#D8D2C4] text-sm"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 bg-[#FAF8F4] border border-[#D8D2C4] text-sm"
        >
          <option value="all">All Statuses</option>
          {ORDER_STATUS_STEPS.map((st) => (
            <option key={st} value={st}>
              {st.replace(/_/g, " ")}
            </option>
          ))}
        </select>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-sm text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
              <th className="p-3">Order #</th>
              <th className="p-3">Items</th>
              <th className="p-3">Grand Total</th>
              <th className="p-3">Method</th>
              <th className="p-3">Payment Status</th>
              <th className="p-3">Order Status</th>
              <th className="p-3">Date</th>
              <th className="p-3 text-right">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {filtered.map((o) => (
              <tr key={o.id} className="hover:bg-[#FAF8F4]/70">
                <td className="p-3 font-mono font-semibold">{o.order_number}</td>
                <td className="p-3">{o.items.length}</td>
                <td className="p-3 font-semibold text-[#8C6B38]">
                  {formatPrice(Number(o.grand_total))}
                </td>
                <td className="p-3 uppercase text-xs">{o.payment_method}</td>
                <td className="p-3 text-xs">{o.payment_status}</td>
                <td className="p-3">
                  <span className="px-2 py-0.5 bg-[#FAF8F4] border border-[#D8D2C4] text-xs capitalize">
                    {o.status.replace(/_/g, " ")}
                  </span>
                </td>
                <td className="p-3 text-xs">{new Date(o.created_at).toLocaleDateString()}</td>
                <td className="p-3 text-right">
                  <Link
                    to={`/admin/orders/${o.order_number}`}
                    className="px-3 py-1.5 bg-[#1E2A32] text-white text-xs"
                  >
                    Manage
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminOrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const orderQuery = useQuery({
    queryKey: ["admin-order", id],
    queryFn: () => fetchAdminOrderDetail(id || ""),
    enabled: Boolean(id),
  });
  const [nextStatus, setNextStatus] = useState("");
  const [courier, setCourier] = useState("");
  const [tracking, setTracking] = useState("");
  const [notice, setNotice] = useState("");
  const [err, setErr] = useState("");

  const order = orderQuery.data;
  if (!order) {
    return <p className="text-sm text-[#1E2A32]/70">Loading order details...</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between border-b border-[#D8D2C4] pb-4">
        <div>
          <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
            Order Dossier
          </p>
          <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">{order.order_number}</h1>
        </div>
        <Link to="/admin/orders" className="px-4 py-2 border border-[#D8D2C4] bg-white text-xs">
          Back to Orders
        </Link>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-xs">{notice}</div>
      )}
      {err && <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs">{err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {/* Customer & Shipping Address Card */}
          {(order.customer || order.shipping_address) && (
            <div className="bg-white border border-[#D8D2C4] p-5 grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div>
                <h2 className="font-serif text-lg text-[#1E2A32] mb-2">Customer Details</h2>
                {order.customer && (
                  <div className="space-y-1">
                    <p className="font-semibold text-sm">{order.customer.full_name}</p>
                    <p>
                      {order.customer.email}{" "}
                      <span
                        className={`ml-1 px-1.5 py-0.5 text-[10px] ${
                          order.customer.is_verified
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-amber-50 text-amber-800"
                        }`}
                      >
                        {order.customer.is_verified ? "Verified" : "Unverified"}
                      </span>
                    </p>
                    <p>
                      {order.customer.phone || "—"}{" "}
                      <span className="ml-1 px-1.5 py-0.5 text-[10px] bg-[#FAF8F4] border border-[#D8D2C4]">
                        {order.customer.is_mobile_verified ? "Mobile Verified" : "Unverified"}
                      </span>
                    </p>
                  </div>
                )}
              </div>
              <div>
                <h2 className="font-serif text-lg text-[#1E2A32] mb-2">Delivery Address</h2>
                {order.shipping_address ? (
                  <div className="space-y-1 text-[#1E2A32]/85">
                    <p className="font-semibold">{order.shipping_address.full_name}</p>
                    <p>{order.shipping_address.line1}</p>
                    {order.shipping_address.line2 && <p>{order.shipping_address.line2}</p>}
                    <p>
                      {order.shipping_address.city}, {order.shipping_address.state} —{" "}
                      {order.shipping_address.postal_code}
                    </p>
                    <p>{order.shipping_address.phone}</p>
                  </div>
                ) : (
                  <p className="text-[#1E2A32]/60">No address snapshot attached</p>
                )}
              </div>
            </div>
          )}

          <div className="bg-white border border-[#D8D2C4] p-5 space-y-4">
            <h2 className="font-serif text-xl">Purchased Sarees</h2>
            <div className="divide-y divide-[#D8D2C4]">
              {order.items.map((item) => (
                <div key={item.id} className="py-3 flex items-center justify-between gap-3 text-sm">
                  <div className="flex items-center gap-3">
                    {item.image_url && (
                      <img
                        src={item.image_url}
                        alt={item.product_name}
                        className="w-12 h-14 object-cover border border-[#D8D2C4] shrink-0"
                      />
                    )}
                    <div>
                      <p className="font-medium">{item.product_name}</p>
                      <p className="text-xs text-[#1E2A32]/70">
                        SKU {item.sku} · {item.size} · {item.colour} ·{" "}
                        {formatPrice(Number(item.unit_price))} × {item.quantity}
                      </p>
                    </div>
                  </div>
                  <span className="font-semibold">{formatPrice(Number(item.line_total))}</span>
                </div>
              ))}
            </div>

            <div className="border-t border-[#D8D2C4] pt-3 space-y-1.5 text-xs">
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span>{formatPrice(Number(order.subtotal))}</span>
              </div>
              <div className="flex justify-between">
                <span>Discount</span>
                <span>-{formatPrice(Number(order.discount_total))}</span>
              </div>
              <div className="flex justify-between">
                <span>Applicable GST</span>
                <span>{formatPrice(Number(order.tax_total))}</span>
              </div>
              <div className="flex justify-between">
                <span>Shipping</span>
                <span>{formatPrice(Number(order.shipping_total))}</span>
              </div>
              <div className="flex justify-between font-semibold text-sm pt-2 border-t border-[#D8D2C4]">
                <span>Final Payable</span>
                <span className="text-[#8C6B38]">{formatPrice(Number(order.grand_total))}</span>
              </div>
            </div>
          </div>
        </div>

        <div className="bg-white border border-[#D8D2C4] p-5 space-y-4">
          <h2 className="font-serif text-xl">Update Fulfilment</h2>
          <div>
            <label className="block text-xs font-semibold uppercase mb-1">Order Status</label>
            <select
              value={nextStatus || order.status}
              onChange={(e) => setNextStatus(e.target.value)}
              className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
            >
              {ORDER_STATUS_STEPS.map((st) => (
                <option key={st} value={st}>
                  {st.replace(/_/g, " ")}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase mb-1">Courier Name</label>
            <input
              defaultValue={order.shipment?.courier_name || ""}
              onChange={(e) => setCourier(e.target.value)}
              placeholder="BlueDart Atelier / Shiprocket"
              className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase mb-1">Tracking Number</label>
            <input
              defaultValue={order.shipment?.tracking_number || ""}
              onChange={(e) => setTracking(e.target.value)}
              placeholder="VAELTRK..."
              className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
            />
          </div>
          <button
            type="button"
            onClick={async () => {
              setErr("");
              setNotice("");
              try {
                await updateAdminOrder(order.order_number, {
                  status: nextStatus || order.status,
                  courier_name: courier || undefined,
                  tracking_number: tracking || undefined,
                });
                setNotice("Order status and shipment updated.");
                queryClient.invalidateQueries({ queryKey: ["admin-order", id] });
                queryClient.invalidateQueries({ queryKey: ["admin-orders"] });
              } catch (e) {
                setErr(e instanceof Error ? e.message : "Unable to update order");
              }
            }}
            className="w-full py-2.5 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-wider"
          >
            Save Order Update
          </button>

          <div className="pt-3 border-t border-[#D8D2C4] text-xs space-y-1">
            <p>
              <strong>Payment Method:</strong> {order.payment_method.toUpperCase()}
            </p>
            <p>
              <strong>Payment Status:</strong> {order.payment_status}
            </p>
            {order.payment?.provider_order_id && (
              <p className="font-mono text-[11px]">RZP Order: {order.payment.provider_order_id}</p>
            )}
            {order.payment?.provider_payment_id && (
              <p className="font-mono text-[11px]">
                RZP Payment: {order.payment.provider_payment_id}
              </p>
            )}
            {Number(order.refund_amount || 0) > 0 && (
              <p className="text-rose-700 font-semibold">
                Refunded: {formatPrice(Number(order.refund_amount))}
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export function AdminCustomersPage() {
  const [searchParams] = useSearchParams();
  const [q, setQ] = useState(searchParams.get("q") || "");
  const [verifiedFilter, setVerifiedFilter] = useState<"all" | "verified" | "unverified">("all");

  const customersQuery = useQuery({
    queryKey: ["admin-customers-summary", q, verifiedFilter],
    queryFn: () =>
      fetchAdminCustomersSummary(
        q,
        verifiedFilter === "all" ? undefined : verifiedFilter === "verified",
      ),
  });

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Client Directory
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Customers</h1>
      </div>

      <div className="bg-white border border-[#D8D2C4] p-4 flex flex-wrap gap-3">
        <input
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search name, email, or phone..."
          className="flex-1 min-w-[220px] px-3 py-2 bg-[#FAF8F4] border border-[#D8D2C4] text-sm"
        />
        <select
          value={verifiedFilter}
          onChange={(e) => setVerifiedFilter(e.target.value as "all" | "verified" | "unverified")}
          className="px-3 py-2 bg-[#FAF8F4] border border-[#D8D2C4] text-sm"
        >
          <option value="all">All Verification States</option>
          <option value="verified">Email Verified</option>
          <option value="unverified">Unverified</option>
        </select>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-sm text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
              <th className="p-3">Name</th>
              <th className="p-3">Email & Mobile</th>
              <th className="p-3">Verification</th>
              <th className="p-3">Orders</th>
              <th className="p-3">Lifetime Spend</th>
              <th className="p-3">Account</th>
              <th className="p-3 text-right">Profile</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {(customersQuery.data || []).map((c) => (
              <tr key={c.id}>
                <td className="p-3 font-medium">{c.full_name}</td>
                <td className="p-3 text-xs">
                  <div>{c.email}</div>
                  <div className="text-[#1E2A32]/65">{c.phone || "—"}</div>
                </td>
                <td className="p-3 text-xs">
                  <span
                    className={`px-2 py-0.5 mr-1 ${
                      c.is_verified
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-amber-50 text-amber-800"
                    }`}
                  >
                    Email: {c.is_verified ? "Verified" : "Unverified"}
                  </span>
                  <span className="px-2 py-0.5 bg-[#FAF8F4] border border-[#D8D2C4]">
                    Mobile: {c.is_mobile_verified ? "Verified" : "Unverified"}
                  </span>
                </td>
                <td className="p-3">{c.total_orders}</td>
                <td className="p-3 font-semibold text-[#8C6B38]">
                  {formatPrice(Number(c.total_spent))}
                </td>
                <td className="p-3 text-xs">
                  {c.is_active ? (
                    <span className="text-emerald-700 font-medium">Active</span>
                  ) : (
                    <span className="text-red-700 font-medium">Suspended</span>
                  )}
                </td>
                <td className="p-3 text-right">
                  <Link
                    to={`/admin/customers/${c.id}`}
                    className="px-3 py-1.5 bg-[#1E2A32] text-white text-xs"
                  >
                    Inspect
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminCustomerDetailPage() {
  const { id } = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const detailQuery = useQuery({
    queryKey: ["admin-customer-detail", id],
    queryFn: () => fetchAdminCustomerDetail(id || ""),
    enabled: Boolean(id),
  });
  const [noteText, setNoteText] = useState("");
  const [suspendReason, setSuspendReason] = useState("Policy review hold");

  const data = detailQuery.data;
  if (!data) return <p className="text-sm">Loading customer dossier...</p>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between border-b border-[#D8D2C4] pb-4">
        <div>
          <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
            Customer Dossier
          </p>
          <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">{data.profile.full_name}</h1>
        </div>
        <Link to="/admin/customers" className="px-4 py-2 border border-[#D8D2C4] bg-white text-xs">
          Back to Customers
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white border border-[#D8D2C4] p-5 space-y-3 text-xs">
          <h2 className="font-serif text-xl text-[#1E2A32]">Account Status</h2>
          <p>
            <strong>Email:</strong> {data.profile.email} (
            {data.profile.is_verified ? "Verified" : "Unverified"})
          </p>
          <p>
            <strong>Mobile:</strong> {data.profile.phone || "—"} (
            {data.profile.is_mobile_verified ? "Verified" : "Unverified"})
          </p>
          <p>
            <strong>Status:</strong> {data.profile.is_active ? "Active" : "Suspended"}
          </p>
          {data.profile.is_active ? (
            <div className="pt-2 space-y-2">
              <input
                value={suspendReason}
                onChange={(e) => setSuspendReason(e.target.value)}
                className="w-full px-2.5 py-1.5 border border-[#D8D2C4]"
              />
              <button
                type="button"
                onClick={async () => {
                  await updateCustomerStatus(data.profile.id, false, suspendReason);
                  queryClient.invalidateQueries({ queryKey: ["admin-customer-detail", id] });
                }}
                className="w-full py-2 border border-red-300 text-red-700 font-semibold uppercase"
              >
                Suspend Account
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={async () => {
                await updateCustomerStatus(data.profile.id, true);
                queryClient.invalidateQueries({ queryKey: ["admin-customer-detail", id] });
              }}
              className="w-full py-2 bg-[#8C6B38] text-white font-semibold uppercase"
            >
              Reactivate Account
            </button>
          )}
        </div>

        <div className="lg:col-span-2 bg-white border border-[#D8D2C4] p-5 space-y-4">
          <h2 className="font-serif text-xl text-[#1E2A32]">Internal Support Notes</h2>
          <div className="flex gap-2">
            <input
              value={noteText}
              onChange={(e) => setNoteText(e.target.value)}
              placeholder="Add internal concierge or support note..."
              className="flex-1 px-3 py-2 border border-[#D8D2C4] text-xs"
            />
            <button
              type="button"
              onClick={async () => {
                if (!noteText.trim()) return;
                await addCustomerNote(data.profile.id, noteText);
                setNoteText("");
                queryClient.invalidateQueries({ queryKey: ["admin-customer-detail", id] });
              }}
              className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase"
            >
              Add Note
            </button>
          </div>
          <div className="space-y-2">
            {data.notes.map((n) => (
              <div key={n.id} className="p-3 bg-[#FAF8F4] border border-[#D8D2C4] text-xs">
                <p>{n.note}</p>
                <p className="text-[10px] text-[#1E2A32]/60 mt-1">
                  {new Date(n.created_at).toLocaleString()}
                </p>
              </div>
            ))}
          </div>

          <h2 className="font-serif text-xl text-[#1E2A32] pt-3">Order History</h2>
          <div className="divide-y divide-[#D8D2C4] text-xs">
            {data.orders.map((o) => (
              <div key={o.id} className="py-2 flex items-center justify-between">
                <Link to={`/admin/orders/${o.order_number}`} className="font-mono text-[#8C6B38]">
                  {o.order_number}
                </Link>
                <span>{o.status}</span>
                <strong>{formatPrice(Number(o.grand_total))}</strong>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

export function AdminPaymentsPage() {
  const paymentsQuery = useQuery({
    queryKey: ["admin-payments"],
    queryFn: () => fetchAdminPayments(),
  });
  const webhooksQuery = useQuery({ queryKey: ["admin-webhooks"], queryFn: fetchAdminWebhooks });

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Reconciliation & Ledger
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Payments</h1>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-sm text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
              <th className="p-3">Order #</th>
              <th className="p-3">Customer</th>
              <th className="p-3">Provider</th>
              <th className="p-3">Provider Ref</th>
              <th className="p-3">Amount</th>
              <th className="p-3">Status</th>
              <th className="p-3">Date</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {(paymentsQuery.data || []).map((p) => (
              <tr key={p.id}>
                <td className="p-3 font-mono text-xs">{p.order_number}</td>
                <td className="p-3 text-xs">{p.customer_name || p.customer_email}</td>
                <td className="p-3 uppercase text-xs">{p.provider}</td>
                <td className="p-3 font-mono text-xs">
                  {p.provider_payment_id || p.provider_order_id || "COD"}
                </td>
                <td className="p-3 font-semibold">{formatPrice(p.amount)}</td>
                <td className="p-3 text-xs font-medium">{p.status}</td>
                <td className="p-3 text-xs">{new Date(p.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="bg-white border border-[#D8D2C4] p-5">
        <h2 className="font-serif text-xl mb-3">Verified Webhook Events</h2>
        <div className="text-xs divide-y divide-[#D8D2C4]">
          {(webhooksQuery.data || []).map((w) => (
            <div key={w.id} className="py-2 flex justify-between">
              <span className="font-mono">{w.event_id}</span>
              <span>{w.event_type}</span>
              <span>{new Date(w.processed_at).toLocaleString()}</span>
            </div>
          ))}
          {!(webhooksQuery.data || []).length && (
            <p className="text-[#1E2A32]/60 py-2">No webhook deliveries logged yet.</p>
          )}
        </div>
      </div>
    </div>
  );
}

export function AdminRefundsPage() {
  const queryClient = useQueryClient();
  const refundsQuery = useQuery({ queryKey: ["admin-refunds"], queryFn: fetchAdminRefunds });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["admin-refunds"] });
    queryClient.invalidateQueries({ queryKey: ["admin-orders"] });
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Returns & Claims
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Refund Management</h1>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-sm text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
              <th className="p-3">Refund ID</th>
              <th className="p-3">Amount</th>
              <th className="p-3">Reason</th>
              <th className="p-3">Status</th>
              <th className="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {(refundsQuery.data || []).map((r) => (
              <tr key={r.id}>
                <td className="p-3 font-mono text-xs">{r.id}</td>
                <td className="p-3 font-semibold text-[#8C6B38]">
                  {formatPrice(Number(r.amount))}
                </td>
                <td className="p-3 text-xs">{r.reason}</td>
                <td className="p-3 text-xs font-medium capitalize">{r.status}</td>
                <td className="p-3 text-right space-x-2">
                  {r.status === "requested" && (
                    <>
                      <button
                        type="button"
                        onClick={async () => {
                          await updateAdminRefund(r.id, "approved");
                          refresh();
                        }}
                        className="px-2.5 py-1 border border-[#D8D2C4] text-xs"
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await updateAdminRefund(r.id, "rejected");
                          refresh();
                        }}
                        className="px-2.5 py-1 border border-red-200 text-red-700 text-xs"
                      >
                        Reject
                      </button>
                    </>
                  )}
                  {(r.status === "requested" || r.status === "approved") && (
                    <button
                      type="button"
                      onClick={async () => {
                        await processAdminRefund(r.id);
                        refresh();
                      }}
                      className="px-3 py-1 bg-[#8C6B38] text-white text-xs"
                    >
                      Process Gateway Refund
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminShipmentsPage() {
  const shipmentsQuery = useQuery({ queryKey: ["admin-shipments"], queryFn: fetchAdminShipments });

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Shiprocket & Courier Tracking
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Shipments</h1>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-sm text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
              <th className="p-3">Order #</th>
              <th className="p-3">Recipient</th>
              <th className="p-3">PIN Code</th>
              <th className="p-3">Courier</th>
              <th className="p-3">Tracking #</th>
              <th className="p-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {(shipmentsQuery.data || []).map((s) => (
              <tr key={s.id}>
                <td className="p-3 font-mono text-xs">
                  <Link to={`/admin/orders/${s.order_number}`} className="text-[#8C6B38] underline">
                    {s.order_number}
                  </Link>
                </td>
                <td className="p-3 text-xs">{s.recipient}</td>
                <td className="p-3 font-mono text-xs">{s.postal_code}</td>
                <td className="p-3 text-xs">{s.courier_name || s.provider}</td>
                <td className="p-3 font-mono text-xs">{s.tracking_number || "Pending dispatch"}</td>
                <td className="p-3 text-xs capitalize">{s.status.replace(/_/g, " ")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
