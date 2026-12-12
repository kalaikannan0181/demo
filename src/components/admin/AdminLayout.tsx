import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Award,
  BarChart3,
  Bell,
  Boxes,
  ChevronLeft,
  ChevronRight,
  CreditCard,
  ExternalLink,
  FolderTree,
  Image as ImageIcon,
  LayoutDashboard,
  LayoutTemplate,
  LogOut,
  Menu,
  MessageSquare,
  Package,
  PanelLeftClose,
  RotateCcw,
  Search,
  Settings,
  ShieldCheck,
  ShoppingBag,
  Tag,
  TicketPercent,
  Truck,
  Users,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from "react-router";
import {
  fetchAdminNotifications,
  hasStaffRole,
  markAllAdminNotificationsRead,
  markAdminNotificationRead,
} from "../../api/admin";
import { formatPrice } from "../../data/catalog";
import { useAuth } from "../../state/auth";

const NAV_GROUPS = [
  {
    label: "Overview",
    items: [
      { to: "/admin/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { to: "/admin/reports", label: "Reports & Analytics", icon: BarChart3 },
      { to: "/admin/notifications", label: "Notifications", icon: Bell },
    ],
  },
  {
    label: "Catalogue & Studio",
    items: [
      { to: "/admin/products", label: "Products", icon: ShoppingBag },
      { to: "/admin/media", label: "Media Studio", icon: ImageIcon },
      { to: "/admin/pricing", label: "Price Studio", icon: Tag },
      { to: "/admin/categories", label: "Categories", icon: FolderTree },
      { to: "/admin/collections", label: "Collections", icon: Award },
      { to: "/admin/inventory", label: "Inventory", icon: Boxes },
    ],
  },
  {
    label: "Sales & Fulfilment",
    items: [
      { to: "/admin/orders", label: "Orders", icon: Package },
      { to: "/admin/customers", label: "Customers", icon: Users },
      { to: "/admin/payments", label: "Payments", icon: CreditCard },
      { to: "/admin/refunds", label: "Refunds", icon: RotateCcw },
      { to: "/admin/shipments", label: "Shipping", icon: Truck },
    ],
  },
  {
    label: "Growth & Content",
    items: [
      { to: "/admin/coupons", label: "Coupons & Discounts", icon: TicketPercent },
      { to: "/admin/reviews", label: "Reviews", icon: MessageSquare },
      { to: "/admin/homepage", label: "Homepage Management", icon: LayoutTemplate },
    ],
  },
  {
    label: "Governance",
    items: [
      { to: "/admin/staff", label: "Staff Management", icon: ShieldCheck },
      { to: "/admin/settings", label: "Settings", icon: Settings },
      { to: "/admin/activity-logs", label: "Activity Logs", icon: Activity },
    ],
  },
];

function buildBreadcrumbs(pathname: string) {
  const parts = pathname
    .replace(/^\/admin\/?/, "")
    .split("/")
    .filter(Boolean);
  if (!parts.length) return [{ label: "Dashboard", to: "/admin/dashboard" }];
  return parts.map((segment, index) => ({
    label: segment.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
    to: `/admin/${parts.slice(0, index + 1).join("/")}`,
  }));
}

type LiveOrderPopup = {
  id: string;
  order_number: string;
  customer_name: string;
  product_name: string;
  quantity: number;
  amount: number | string;
  payment_method: string;
  status: string;
};

function playChime() {
  try {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(660, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.14);
    gain.gain.setValueAtTime(0.08, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.3);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.3);
  } catch {
    // Audio playback blocked by browser autoplay policy
  }
}

export function AdminLayout() {
  const { user, loading, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [soundEnabled, setSoundEnabled] = useState(true);
  const [orderPopup, setOrderPopup] = useState<LiveOrderPopup | null>(null);
  const seenNotifIds = useRef<Set<string>>(new Set());

  const isStaff = Boolean(user && hasStaffRole(user.roles));

  const notificationsQuery = useQuery({
    queryKey: ["admin-notifications"],
    queryFn: fetchAdminNotifications,
    enabled: isStaff,
    refetchInterval: 15_000,
  });

  useEffect(() => {
    const items = notificationsQuery.data?.items || [];
    if (!seenNotifIds.current.size) {
      items.forEach((n) => seenNotifIds.current.add(n.id));
      return;
    }
    const freshOrder = items.find(
      (n) => !n.is_read && n.category === "order" && !seenNotifIds.current.has(n.id),
    );
    items.forEach((n) => seenNotifIds.current.add(n.id));
    if (freshOrder && freshOrder.resource_id) {
      setOrderPopup({
        id: freshOrder.id,
        order_number: freshOrder.resource_id,
        customer_name: freshOrder.message.split(" · ")[0] || "Customer",
        product_name: freshOrder.message.split(" · ")[1] || "VAEL Saree",
        quantity: 1,
        amount: freshOrder.message.split(" · ")[2] || "",
        payment_method: freshOrder.message.split(" · ")[3] || "",
        status: freshOrder.message.split(" · ")[4] || "Confirmed",
      });
      if (soundEnabled) playChime();
    }
  }, [notificationsQuery.data, soundEnabled]);

  useEffect(() => {
    if (!isStaff) return;
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(`${proto}//${window.location.host}/api/v1/ws/orders`);
      ws.onmessage = (event) => {
        queryClient.invalidateQueries({ queryKey: ["admin-notifications"] });
        queryClient.invalidateQueries({ queryKey: ["admin-orders"] });
        queryClient.invalidateQueries({ queryKey: ["admin-analytics"] });
        try {
          const data = JSON.parse(event.data);
          if (data?.type === "admin.new_order" && data.order_number) {
            setOrderPopup({
              id: data.order_number,
              order_number: data.order_number,
              customer_name: data.customer_name || "Customer",
              product_name: data.product_name || "VAEL Saree",
              quantity: data.quantity || 1,
              amount: data.amount ?? 0,
              payment_method: data.payment_method || "Razorpay",
              status: data.status || "confirmed",
            });
            if (soundEnabled) playChime();
          }
        } catch {
          // Ignore non-JSON ping
        }
      };
    } catch {
      // Polling fallback remains active
    }
    return () => {
      ws?.close();
    };
  }, [isStaff, queryClient, soundEnabled]);

  if (loading) {
    return (
      <div className="min-h-screen bg-[#FAF8F4] flex items-center justify-center text-[#1E2A32]">
        <p className="text-xs uppercase tracking-[0.2em]">Verifying VAEL Executive Session...</p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/admin/login" replace state={{ from: location.pathname }} />;
  }

  if (!isStaff) {
    return (
      <div className="min-h-screen bg-[#FAF8F4] flex items-center justify-center p-6">
        <div className="max-w-md w-full bg-white border border-[#D8D2C4] p-8 text-[#1E2A32]">
          <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
            Restricted Portal
          </p>
          <h1 className="mt-2 text-2xl font-serif text-[#1E2A32]">Administrator Access Required</h1>
          <p className="mt-3 text-sm text-[#1E2A32]/75">
            Signed in as <strong>{user.email}</strong> without staff privileges. Sign in with an
            authorized VAEL staff account to enter the management console.
          </p>
          <div className="mt-6 flex gap-3">
            <Link
              to="/"
              className="px-4 py-2.5 border border-[#D8D2C4] text-xs uppercase tracking-wider font-medium hover:bg-[#FAF8F4]"
            >
              Return to Storefront
            </Link>
            <button
              type="button"
              onClick={async () => {
                await logout();
                navigate("/admin/login");
              }}
              className="px-4 py-2.5 bg-[#8C6B38] text-white text-xs uppercase tracking-wider font-medium hover:opacity-95"
            >
              Switch Account
            </button>
          </div>
        </div>
      </div>
    );
  }

  const unreadCount = notificationsQuery.data?.unread_count ?? 0;
  const recentNotifications = notificationsQuery.data?.items?.slice(0, 6) ?? [];
  const breadcrumbs = buildBreadcrumbs(location.pathname);

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim();
    if (!q) return;
    if (q.toUpperCase().startsWith("VAEL")) {
      navigate(`/admin/orders?q=${encodeURIComponent(q)}`);
    } else if (q.includes("@")) {
      navigate(`/admin/customers?q=${encodeURIComponent(q)}`);
    } else {
      navigate(`/admin/products?q=${encodeURIComponent(q)}`);
    }
  };

  const renderNav = (onNavigate?: () => void) => (
    <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
      {NAV_GROUPS.map((group) => (
        <div key={group.label}>
          {!collapsed && (
            <p className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-[#D8D2C4]/60">
              {group.label}
            </p>
          )}
          <div className="space-y-0.5">
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={onNavigate}
                  title={item.label}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2 rounded text-[13px] transition-colors ${
                      isActive
                        ? "bg-[#8C6B38] text-white font-medium"
                        : "text-[#FAF8F4]/80 hover:bg-white/10 hover:text-white"
                    }`
                  }
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </NavLink>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen bg-[#FAF8F4] text-[#1E2A32] flex">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col bg-[#1E2A32] text-[#FAF8F4] border-r border-[#1E2A32] transition-all duration-200 shrink-0 ${
          collapsed ? "w-16" : "w-64"
        }`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-white/10">
          {!collapsed ? (
            <Link to="/admin/dashboard" className="flex flex-col">
              <span className="font-serif text-xl tracking-[0.18em] text-white">VAEL</span>
              <span className="text-[10px] uppercase tracking-[0.2em] text-[#D8D2C4]">
                Atelier Admin
              </span>
            </Link>
          ) : (
            <span className="font-serif text-lg text-white mx-auto">V</span>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((v) => !v)}
            className="p-1.5 rounded text-[#D8D2C4] hover:text-white hover:bg-white/10"
            aria-label="Toggle sidebar"
          >
            {collapsed ? (
              <ChevronRight className="w-4 h-4" />
            ) : (
              <PanelLeftClose className="w-4 h-4" />
            )}
          </button>
        </div>
        {renderNav()}
        <div className="p-3 border-t border-white/10">
          <Link
            to="/"
            className="flex items-center gap-2.5 px-3 py-2 text-xs text-[#D8D2C4] hover:text-white hover:bg-white/10 rounded"
          >
            <ExternalLink className="w-4 h-4 shrink-0" />
            {!collapsed && <span>Customer Storefront</span>}
          </Link>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-72 bg-[#1E2A32] text-[#FAF8F4] flex flex-col h-full">
            <div className="h-16 px-4 flex items-center justify-between border-b border-white/10">
              <span className="font-serif text-xl tracking-[0.18em]">VAEL ADMIN</span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                className="p-1.5 text-[#D8D2C4]"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            {renderNav(() => setMobileOpen(false))}
          </div>
          <button
            type="button"
            className="flex-1 bg-black/40"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          />
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-[#D8D2C4] px-4 lg:px-8 flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 border border-[#D8D2C4] text-[#1E2A32]"
              aria-label="Open menu"
            >
              <Menu className="w-4 h-4" />
            </button>
            <nav aria-label="Breadcrumb" className="hidden sm:flex items-center gap-1.5 text-xs">
              <Link to="/admin/dashboard" className="text-[#1E2A32]/60 hover:text-[#1E2A32]">
                Admin
              </Link>
              {breadcrumbs.map((bc) => (
                <span key={bc.to} className="flex items-center gap-1.5">
                  <ChevronLeft className="w-3 h-3 rotate-180 text-[#8C6B38]" />
                  <Link to={bc.to} className="font-medium text-[#1E2A32] hover:text-[#8C6B38]">
                    {bc.label}
                  </Link>
                </span>
              ))}
            </nav>
          </div>

          <form
            onSubmit={handleGlobalSearch}
            className="flex-1 max-w-md hidden md:flex items-center"
          >
            <div className="relative w-full">
              <Search className="w-4 h-4 text-[#1E2A32]/50 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search products, VAEL order #, or customer email..."
                className="w-full pl-9 pr-3 py-1.5 text-sm bg-[#FAF8F4] border border-[#D8D2C4] focus:outline-none focus:border-[#8C6B38]"
              />
            </div>
          </form>

          <div className="flex items-center gap-3">
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((v) => !v)}
                className="relative p-2 border border-[#D8D2C4] bg-[#FAF8F4] hover:border-[#8C6B38]"
                aria-label="Notifications"
              >
                <Bell className="w-4 h-4 text-[#1E2A32]" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1.5 -right-1.5 min-w-[18px] h-[18px] px-1 rounded-full bg-[#8C6B38] text-white text-[10px] font-semibold flex items-center justify-center">
                    {unreadCount}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 bg-white border border-[#D8D2C4] shadow-lg z-40 p-3">
                  <div className="flex items-center justify-between pb-2 border-b border-[#D8D2C4]">
                    <span className="text-xs font-semibold uppercase tracking-wider">
                      Alerts ({unreadCount})
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => setSoundEnabled((v) => !v)}
                        className="text-[10px] px-1.5 py-0.5 border border-[#D8D2C4]"
                      >
                        Sound: {soundEnabled ? "On" : "Off"}
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await markAllAdminNotificationsRead();
                          queryClient.invalidateQueries({ queryKey: ["admin-notifications"] });
                        }}
                        className="text-[11px] text-[#8C6B38] hover:underline"
                      >
                        Mark all read
                      </button>
                    </div>
                  </div>
                  <div className="max-h-72 overflow-y-auto divide-y divide-[#D8D2C4]/60">
                    {recentNotifications.length === 0 ? (
                      <p className="py-4 text-xs text-center text-[#1E2A32]/60">No notifications</p>
                    ) : (
                      recentNotifications.map((item) => (
                        <button
                          type="button"
                          key={item.id}
                          onClick={async () => {
                            if (!item.is_read) {
                              await markAdminNotificationRead(item.id);
                              queryClient.invalidateQueries({ queryKey: ["admin-notifications"] });
                            }
                            setNotifOpen(false);
                            if (item.resource_id?.startsWith("VAEL-")) {
                              navigate(`/admin/orders/${item.resource_id}`);
                            } else {
                              navigate("/admin/notifications");
                            }
                          }}
                          className="w-full text-left py-2.5 text-xs hover:bg-[#FAF8F4]"
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-[#1E2A32]">{item.title}</span>
                            {!item.is_read && (
                              <span className="w-2 h-2 rounded-full bg-[#8C6B38]" />
                            )}
                          </div>
                          <p className="text-[#1E2A32]/75 mt-0.5">{item.message}</p>
                        </button>
                      ))
                    )}
                  </div>
                  <Link
                    to="/admin/notifications"
                    onClick={() => setNotifOpen(false)}
                    className="block mt-2 pt-2 border-t border-[#D8D2C4] text-center text-xs font-medium text-[#8C6B38]"
                  >
                    Open Notification Centre
                  </Link>
                </div>
              )}
            </div>

            <div className="hidden sm:flex flex-col text-right leading-tight">
              <span className="text-xs font-semibold text-[#1E2A32]">{user.full_name}</span>
              <span className="text-[10px] uppercase tracking-wider text-[#8C6B38]">
                {user.roles.filter((r) => r !== "customer").join(", ") || "Staff"}
              </span>
            </div>

            <button
              type="button"
              onClick={async () => {
                await logout();
                navigate("/admin/login");
              }}
              className="p-2 border border-[#D8D2C4] hover:border-[#8C6B38] text-[#1E2A32]"
              title="Sign Out"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>
      </div>

      {orderPopup && (
        <div className="fixed top-20 right-5 z-50 w-80 bg-white border-2 border-[#8C6B38] shadow-2xl p-4 text-[#1E2A32]">
          <div className="flex items-center justify-between border-b border-[#D8D2C4] pb-2">
            <span className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#8C6B38]">
              NEW ORDER RECEIVED
            </span>
            <button
              type="button"
              onClick={() => setOrderPopup(null)}
              className="text-[#1E2A32]/60 hover:text-[#1E2A32]"
              aria-label="Dismiss order notification"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="mt-2.5 space-y-1 text-xs">
            <p className="font-mono font-semibold text-sm">Order: #{orderPopup.order_number}</p>
            <p>
              <strong>Customer:</strong> {orderPopup.customer_name}
            </p>
            <p>
              <strong>Product:</strong> {orderPopup.product_name} (Qty {orderPopup.quantity})
            </p>
            <p>
              <strong>Amount:</strong>{" "}
              {typeof orderPopup.amount === "number"
                ? formatPrice(orderPopup.amount)
                : orderPopup.amount}
            </p>
            <p className="capitalize">
              <strong>Payment:</strong> {orderPopup.payment_method} · <strong>Status:</strong>{" "}
              {orderPopup.status}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              const ord = orderPopup.order_number;
              setOrderPopup(null);
              navigate(`/admin/orders/${ord}`);
            }}
            className="mt-3 w-full py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-wider hover:opacity-95"
          >
            VIEW ORDER
          </button>
        </div>
      )}
    </div>
  );
}
