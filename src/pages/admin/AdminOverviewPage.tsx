import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowUpRight,
  Boxes,
  CheckCircle2,
  Clock,
  CreditCard,
  IndianRupee,
  Package,
  RotateCcw,
  ShoppingBag,
  Users,
  XCircle,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { fetchAdminAnalytics, fetchAdminDashboard, fetchAdminNotifications } from "../../api/admin";
import { formatPrice } from "../../data/catalog";

const PERIODS = [
  { value: "today", label: "Today" },
  { value: "yesterday", label: "Yesterday" },
  { value: "7d", label: "Last 7 Days" },
  { value: "30d", label: "Last 30 Days" },
  { value: "this_month", label: "This Month" },
  { value: "last_month", label: "Last Month" },
  { value: "yearly", label: "This Year" },
];

export function AdminOverviewPage() {
  const [period, setPeriod] = useState("30d");

  const dashboardQuery = useQuery({
    queryKey: ["admin-dashboard"],
    queryFn: fetchAdminDashboard,
  });

  const analyticsQuery = useQuery({
    queryKey: ["admin-analytics", period],
    queryFn: () => fetchAdminAnalytics(period),
  });

  const notifQuery = useQuery({
    queryKey: ["admin-notifications"],
    queryFn: fetchAdminNotifications,
  });

  const analytics = analyticsQuery.data;
  const dash = dashboardQuery.data;
  const ov = analytics?.overview;
  const maxDayRevenue = Math.max(1, ...(analytics?.sales_series.map((d) => d.revenue) || [1]));

  const kpis = [
    {
      label: "Total Revenue",
      value: formatPrice(ov?.total_revenue ?? Number(dash?.paid_revenue ?? 0)),
      sub: `Net ${formatPrice(ov?.net_revenue ?? 0)}`,
      icon: IndianRupee,
      accent: "text-[#8C6B38]",
    },
    {
      label: "Total Orders",
      value: String(ov?.order_count ?? dash?.total_orders ?? 0),
      sub: `AOV ${formatPrice(ov?.average_order_value ?? 0)}`,
      icon: Package,
      accent: "text-[#1E2A32]",
    },
    {
      label: "Total Customers",
      value: String(analytics?.customer_metrics.total_customers ?? dash?.total_customers ?? 0),
      sub: `${analytics?.customer_metrics.verified_customers ?? 0} verified emails`,
      icon: Users,
      accent: "text-[#1E2A32]",
    },
    {
      label: "Active Products",
      value: String(dash?.active_products ?? ov?.total_products ?? 0),
      sub: `${ov?.total_products ?? 0} total catalogue`,
      icon: ShoppingBag,
      accent: "text-[#1E2A32]",
    },
    {
      label: "Pending Orders",
      value: String(dash?.pending_orders ?? 0),
      sub: `${ov?.processing_orders ?? 0} processing`,
      icon: Clock,
      accent: "text-amber-700",
    },
    {
      label: "Delivered Orders",
      value: String(ov?.delivered_orders ?? dash?.delivered_orders ?? 0),
      sub: `${analytics?.payment_summary.cod_orders ?? 0} COD orders`,
      icon: CheckCircle2,
      accent: "text-emerald-700",
    },
    {
      label: "Cancelled Orders",
      value: String(ov?.cancelled_orders ?? 0),
      sub: `${analytics?.payment_summary.failed ?? 0} failed payments`,
      icon: XCircle,
      accent: "text-rose-700",
    },
    {
      label: "Refund Requests",
      value: String(ov?.pending_refund_requests ?? 0),
      sub: `Processed ${formatPrice(ov?.refunded_total ?? Number(dash?.total_refunds ?? 0))}`,
      icon: RotateCcw,
      accent: "text-[#8C6B38]",
    },
    {
      label: "Low Stock SKUs",
      value: String(ov?.low_stock_products ?? dash?.low_stock_variants ?? 0),
      sub: "Requires restock check",
      icon: Boxes,
      accent: "text-amber-700",
    },
    {
      label: "Captured Payments",
      value: String(analytics?.payment_summary.captured ?? 0),
      sub: `${analytics?.payment_summary.pending ?? 0} pending / COD due`,
      icon: CreditCard,
      accent: "text-emerald-700",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-[#D8D2C4] pb-5">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#8C6B38]">
            Business Overview
          </p>
          <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Executive Command</h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            className="px-3 py-2 bg-white border border-[#D8D2C4] text-xs font-medium text-[#1E2A32] focus:outline-none focus:border-[#8C6B38]"
          >
            {PERIODS.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>
          <Link
            to="/admin/products/new"
            className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-wider hover:opacity-95"
          >
            + Add Saree
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {kpis.map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.label} className="bg-white border border-[#D8D2C4] p-4">
              <div className="flex items-center justify-between text-[#1E2A32]/65">
                <span className="text-[11px] font-semibold uppercase tracking-wider">
                  {item.label}
                </span>
                <Icon className={`w-4 h-4 ${item.accent}`} />
              </div>
              <p className="mt-2 font-serif text-2xl text-[#1E2A32]">{item.value}</p>
              <p className="mt-1 text-xs text-[#1E2A32]/65">{item.sub}</p>
            </div>
          );
        })}
      </div>

      {/* Charts + Order Status */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white border border-[#D8D2C4] p-6">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="font-serif text-xl text-[#1E2A32]">Sales Performance</h2>
              <p className="text-xs text-[#1E2A32]/65">
                PostgreSQL-verified revenue excluding cancelled orders
              </p>
            </div>
            <Link
              to="/admin/reports"
              className="text-xs font-medium text-[#8C6B38] flex items-center gap-1 hover:underline"
            >
              Export CSV <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          {analytics?.sales_series.length ? (
            <div className="h-56 flex items-end gap-2 pt-6 border-b border-[#D8D2C4]">
              {analytics.sales_series.map((bar) => {
                const heightPct = Math.max(6, Math.round((bar.revenue / maxDayRevenue) * 100));
                return (
                  <div key={bar.date} className="flex-1 flex flex-col items-center gap-2 group">
                    <div className="relative w-full flex flex-col items-center justify-end h-44">
                      <span className="opacity-0 group-hover:opacity-100 transition-opacity text-[10px] bg-[#1E2A32] text-white px-1.5 py-0.5 rounded mb-1 whitespace-nowrap">
                        {formatPrice(bar.revenue)} ({bar.orders})
                      </span>
                      <div
                        style={{ height: `${heightPct}%` }}
                        className="w-full max-w-[36px] bg-[#8C6B38] hover:bg-[#1E2A32] transition-colors"
                      />
                    </div>
                    <span className="text-[10px] text-[#1E2A32]/65 truncate max-w-full">
                      {bar.date.slice(5)}
                    </span>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="h-48 flex items-center justify-center border border-dashed border-[#D8D2C4] text-xs text-[#1E2A32]/60">
              No paid order volume recorded in this date window yet.
            </div>
          )}
        </div>

        <div className="bg-white border border-[#D8D2C4] p-6 space-y-5">
          <div>
            <h2 className="font-serif text-xl text-[#1E2A32]">Order Pipeline</h2>
            <p className="text-xs text-[#1E2A32]/65">Live counts by lifecycle state</p>
          </div>
          <div className="space-y-2.5 text-sm">
            {Object.entries(analytics?.orders_by_status || {}).length === 0 ? (
              <p className="text-xs text-[#1E2A32]/60">No orders placed in this period.</p>
            ) : (
              Object.entries(analytics?.orders_by_status || {}).map(([statusKey, count]) => (
                <div
                  key={statusKey}
                  className="flex items-center justify-between py-1.5 border-b border-[#D8D2C4]/60"
                >
                  <span className="capitalize text-xs font-medium">
                    {statusKey.replace(/_/g, " ")}
                  </span>
                  <span className="px-2 py-0.5 bg-[#FAF8F4] border border-[#D8D2C4] text-xs font-semibold">
                    {count}
                  </span>
                </div>
              ))
            )}
          </div>
          <div className="pt-2 border-t border-[#D8D2C4] space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-[#1E2A32]/70">New Customers</span>
              <strong>{analytics?.customer_metrics.new_customers ?? 0}</strong>
            </div>
            <div className="flex justify-between">
              <span className="text-[#1E2A32]/70">Repeat Buyers</span>
              <strong>{analytics?.customer_metrics.repeat_customers ?? 0}</strong>
            </div>
          </div>
        </div>
      </div>

      {/* Top Products & Recent Alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-[#D8D2C4] p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-serif text-xl text-[#1E2A32]">Best-Selling Sarees</h2>
            <Link to="/admin/products" className="text-xs text-[#8C6B38] hover:underline">
              All Products
            </Link>
          </div>
          <div className="divide-y divide-[#D8D2C4]/70">
            {analytics?.top_products.length ? (
              analytics.top_products.map((prod) => (
                <div key={prod.name} className="py-3 flex items-center justify-between text-sm">
                  <div>
                    <p className="font-medium text-[#1E2A32]">{prod.name}</p>
                    <p className="text-xs text-[#1E2A32]/65">{prod.units} units sold</p>
                  </div>
                  <span className="font-semibold text-[#8C6B38]">{formatPrice(prod.revenue)}</span>
                </div>
              ))
            ) : (
              <p className="py-6 text-xs text-[#1E2A32]/60">
                Product velocity data populates as customer orders complete.
              </p>
            )}
          </div>
        </div>

        <div className="bg-white border border-[#D8D2C4] p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-serif text-xl text-[#1E2A32]">Live Operational Feed</h2>
            <Link to="/admin/notifications" className="text-xs text-[#8C6B38] hover:underline">
              Notification Centre
            </Link>
          </div>
          <div className="space-y-3">
            {(notifQuery.data?.items || []).slice(0, 5).map((n) => (
              <div
                key={n.id}
                className="p-3 bg-[#FAF8F4] border border-[#D8D2C4] flex items-start gap-3"
              >
                <AlertTriangle className="w-4 h-4 text-[#8C6B38] shrink-0 mt-0.5" />
                <div className="text-xs">
                  <p className="font-semibold text-[#1E2A32]">{n.title}</p>
                  <p className="text-[#1E2A32]/75 mt-0.5">{n.message}</p>
                </div>
              </div>
            ))}
            {!(notifQuery.data?.items || []).length && (
              <p className="text-xs text-[#1E2A32]/60">No operational alerts yet.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
