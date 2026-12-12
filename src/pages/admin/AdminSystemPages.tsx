import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import {
  createAdminStaff,
  deleteAdminReview,
  fetchAdminAuditLogs,
  fetchAdminNotifications,
  fetchAdminReport,
  fetchAdminReviews,
  fetchAdminSettings,
  fetchAdminStaff,
  markAdminNotificationRead,
  markAllAdminNotificationsRead,
  moderateAdminReview,
  STAFF_ROLE_LIST,
  updateAdminSetting,
  updateAdminStaffRoles,
} from "../../api/admin";

export function AdminReviewsPage() {
  const queryClient = useQueryClient();
  const reviewsQuery = useQuery({
    queryKey: ["admin-reviews"],
    queryFn: () => fetchAdminReviews(),
  });
  const [replies, setReplies] = useState<Record<string, string>>({});

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Feedback Moderation
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Customer Reviews</h1>
      </div>

      <div className="space-y-3">
        {(reviewsQuery.data || []).map((r) => (
          <div key={r.id} className="bg-white border border-[#D8D2C4] p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="font-medium text-sm">{r.product_name}</span>
                <span className="mx-2 text-xs text-[#1E2A32]/60">by {r.author_name}</span>
                <span className="text-xs font-semibold text-[#8C6B38]">{r.rating} / 5 ★</span>
                {r.is_verified_purchase && (
                  <span className="ml-2 px-2 py-0.5 bg-emerald-50 text-emerald-700 text-[10px]">
                    Verified Buyer
                  </span>
                )}
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={async () => {
                    await moderateAdminReview(r.id, { is_approved: !r.is_approved });
                    queryClient.invalidateQueries({ queryKey: ["admin-reviews"] });
                  }}
                  className="px-3 py-1 border border-[#D8D2C4] text-xs"
                >
                  {r.is_approved ? "Hide Review" : "Approve Review"}
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await deleteAdminReview(r.id);
                    queryClient.invalidateQueries({ queryKey: ["admin-reviews"] });
                  }}
                  className="px-3 py-1 border border-red-200 text-red-700 text-xs"
                >
                  Delete
                </button>
              </div>
            </div>
            <p className="text-xs font-semibold">{r.title}</p>
            <p className="text-xs text-[#1E2A32]/80">{r.body}</p>
            <div className="flex gap-2 pt-2">
              <input
                value={replies[r.id] ?? r.admin_reply ?? ""}
                onChange={(e) => setReplies({ ...replies, [r.id]: e.target.value })}
                placeholder="Official VAEL atelier response..."
                className="flex-1 px-3 py-1.5 border border-[#D8D2C4] text-xs"
              />
              <button
                type="button"
                onClick={async () => {
                  await moderateAdminReview(r.id, { admin_reply: replies[r.id] ?? "" });
                  queryClient.invalidateQueries({ queryKey: ["admin-reviews"] });
                }}
                className="px-3 py-1.5 bg-[#1E2A32] text-white text-xs"
              >
                Save Reply
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AdminReportsPage() {
  const [reportType, setReportType] = useState("sales");
  const [period, setPeriod] = useState("30d");
  const reportQuery = useQuery({
    queryKey: ["admin-report", reportType, period],
    queryFn: () => fetchAdminReport(reportType, period),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D8D2C4] pb-4">
        <div>
          <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
            Data Exports
          </p>
          <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Reports & Analytics</h1>
        </div>
        <a
          href={`/api/v1/admin/reports/export?report_type=${encodeURIComponent(reportType)}&period=${encodeURIComponent(period)}`}
          className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase flex items-center gap-2"
        >
          <Download className="w-3.5 h-3.5" /> Export CSV
        </a>
      </div>

      <div className="bg-white border border-[#D8D2C4] p-4 flex flex-wrap gap-3">
        <select
          value={reportType}
          onChange={(e) => setReportType(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-sm"
        >
          <option value="sales">Sales & Orders Report</option>
          <option value="inventory">Inventory Valuation Report</option>
          <option value="coupons">Coupon Redemptions Report</option>
          <option value="refunds">Refund Claims Report</option>
        </select>
        <select
          value={period}
          onChange={(e) => setPeriod(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-sm"
        >
          <option value="7d">Last 7 Days</option>
          <option value="30d">Last 30 Days</option>
          <option value="this_month">This Month</option>
          <option value="yearly">Yearly</option>
        </select>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] uppercase">
              {(reportQuery.data?.columns || []).map((col) => (
                <th key={col} className="p-3">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {(reportQuery.data?.rows || []).map((row, rIdx) => (
              <tr key={rIdx}>
                {row.map((cell, cIdx) => (
                  <td key={cIdx} className="p-3">
                    {String(cell ?? "—")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminNotificationsPage() {
  const queryClient = useQueryClient();
  const notifQuery = useQuery({
    queryKey: ["admin-notifications"],
    queryFn: fetchAdminNotifications,
  });

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between border-b border-[#D8D2C4] pb-4">
        <div>
          <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
            Real-Time Alerts
          </p>
          <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Notification Centre</h1>
        </div>
        <button
          type="button"
          onClick={async () => {
            await markAllAdminNotificationsRead();
            queryClient.invalidateQueries({ queryKey: ["admin-notifications"] });
          }}
          className="px-4 py-2 bg-[#1E2A32] text-white text-xs font-semibold uppercase"
        >
          Mark All Read
        </button>
      </div>

      <div className="space-y-2.5">
        {(notifQuery.data?.items || []).map((n) => (
          <div
            key={n.id}
            className={`p-4 border flex items-center justify-between gap-4 ${
              n.is_read ? "bg-white border-[#D8D2C4]" : "bg-[#FAF8F4] border-[#8C6B38]"
            }`}
          >
            <div>
              <span className="text-[10px] uppercase tracking-wider text-[#8C6B38] font-semibold">
                {n.category}
              </span>
              <h3 className="font-medium text-sm text-[#1E2A32]">{n.title}</h3>
              <p className="text-xs text-[#1E2A32]/75">{n.message}</p>
              <p className="text-[10px] text-[#1E2A32]/50 mt-1">
                {new Date(n.created_at).toLocaleString()}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {n.resource_id?.startsWith("VAEL-") && (
                <Link
                  to={`/admin/orders/${n.resource_id}`}
                  onClick={async () => {
                    if (!n.is_read) {
                      await markAdminNotificationRead(n.id);
                      queryClient.invalidateQueries({ queryKey: ["admin-notifications"] });
                    }
                  }}
                  className="px-3 py-1.5 bg-[#8C6B38] text-white text-xs font-semibold uppercase"
                >
                  VIEW ORDER
                </Link>
              )}
              {!n.is_read && (
                <button
                  type="button"
                  onClick={async () => {
                    await markAdminNotificationRead(n.id);
                    queryClient.invalidateQueries({ queryKey: ["admin-notifications"] });
                  }}
                  className="px-3 py-1.5 border border-[#D8D2C4] bg-white text-xs"
                >
                  Mark Read
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AdminStaffPage() {
  const queryClient = useQueryClient();
  const staffQuery = useQuery({ queryKey: ["admin-staff"], queryFn: fetchAdminStaff });
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("+919800000001");
  const [password, setPassword] = useState("");
  const [selectedRole, setSelectedRole] = useState<string>("product_manager");
  const [notice, setNotice] = useState("");
  const [err, setErr] = useState("");

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          RBAC Permissions
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Staff Management</h1>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-xs">{notice}</div>
      )}
      {err && <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs">{err}</div>}

      <div className="bg-white border border-[#D8D2C4] p-5 grid grid-cols-1 md:grid-cols-6 gap-3">
        <input
          placeholder="Full Name"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          type="email"
          placeholder="Staff Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          placeholder="Mobile"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          type="password"
          placeholder="Password (min 10 chars)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <select
          value={selectedRole}
          onChange={(e) => setSelectedRole(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        >
          {STAFF_ROLE_LIST.map((r) => (
            <option key={r} value={r}>
              {r.replace(/_/g, " ")}
            </option>
          ))}
        </select>
        <button
          type="button"
          onClick={async () => {
            setErr("");
            try {
              await createAdminStaff({
                full_name: fullName,
                email,
                phone,
                password,
                roles: [selectedRole],
              });
              setFullName("");
              setEmail("");
              setPassword("");
              setNotice("Created staff member.");
              queryClient.invalidateQueries({ queryKey: ["admin-staff"] });
            } catch (e) {
              setErr(e instanceof Error ? e.message : "Failed to create staff");
            }
          }}
          className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase"
        >
          Add Staff
        </button>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-sm text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
              <th className="p-3">Staff Member</th>
              <th className="p-3">Email</th>
              <th className="p-3">Assigned Roles</th>
              <th className="p-3 text-right">Switch Role</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {(staffQuery.data || []).map((s) => (
              <tr key={s.id}>
                <td className="p-3 font-medium">{s.full_name}</td>
                <td className="p-3 text-xs">{s.email}</td>
                <td className="p-3 text-xs">{s.roles.join(", ")}</td>
                <td className="p-3 text-right">
                  <select
                    defaultValue={s.roles[0] || "product_manager"}
                    onChange={async (e) => {
                      await updateAdminStaffRoles(s.id, [e.target.value]);
                      setNotice(`Updated role for ${s.email}.`);
                      queryClient.invalidateQueries({ queryKey: ["admin-staff"] });
                    }}
                    className="px-2.5 py-1 border border-[#D8D2C4] text-xs"
                  >
                    {STAFF_ROLE_LIST.map((r) => (
                      <option key={r} value={r}>
                        {r}
                      </option>
                    ))}
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminSettingsPage() {
  const queryClient = useQueryClient();
  const settingsQuery = useQuery({ queryKey: ["admin-settings"], queryFn: fetchAdminSettings });
  const [draftValues, setDraftValues] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");

  const integrations = settingsQuery.data?.integrations;

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Configuration
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Store Settings</h1>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-xs">{notice}</div>
      )}

      {integrations && (
        <div className="bg-white border border-[#D8D2C4] p-5">
          <h2 className="font-serif text-lg mb-3">
            Service Integrations Status (Credentials Masked)
          </h2>
          <div className="grid grid-cols-2 md:grid-cols-6 gap-3 text-xs">
            {Object.entries(integrations).map(([k, configured]) => (
              <div key={k} className="p-3 bg-[#FAF8F4] border border-[#D8D2C4]">
                <p className="font-semibold capitalize">
                  {k.replace("_configured", "").replace("_", " ")}
                </p>
                <p className={configured ? "text-emerald-700 mt-1" : "text-amber-700 mt-1"}>
                  {configured ? "Configured" : "Sandbox / Unset"}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-white border border-[#D8D2C4] divide-y divide-[#D8D2C4]">
        {(settingsQuery.data?.settings || []).map((s) => (
          <div key={s.id} className="p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="min-w-[220px]">
              <p className="font-mono text-xs font-semibold text-[#1E2A32]">{s.key}</p>
              <p className="text-xs text-[#1E2A32]/65">{s.description || s.category}</p>
            </div>
            <div className="flex items-center gap-2 flex-1 max-w-md">
              <input
                value={draftValues[s.key] ?? s.value}
                onChange={(e) => setDraftValues({ ...draftValues, [s.key]: e.target.value })}
                className="flex-1 px-3 py-1.5 border border-[#D8D2C4] text-xs"
              />
              <button
                type="button"
                onClick={async () => {
                  await updateAdminSetting(s.key, { value: draftValues[s.key] ?? s.value });
                  setNotice(`Saved setting "${s.key}".`);
                  queryClient.invalidateQueries({ queryKey: ["admin-settings"] });
                }}
                className="px-3 py-1.5 bg-[#8C6B38] text-white text-xs"
              >
                Save
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AdminActivityLogsPage() {
  const logsQuery = useQuery({
    queryKey: ["admin-audit-logs"],
    queryFn: () => fetchAdminAuditLogs(120),
  });

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Immutable Audit Trail
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Activity Logs</h1>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] uppercase">
              <th className="p-3">Timestamp</th>
              <th className="p-3">Action</th>
              <th className="p-3">Resource</th>
              <th className="p-3">Actor UUID</th>
              <th className="p-3">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {(logsQuery.data || []).map((log) => (
              <tr key={log.id}>
                <td className="p-3 whitespace-nowrap">
                  {new Date(log.created_at).toLocaleString()}
                </td>
                <td className="p-3 font-mono font-semibold text-[#8C6B38]">{log.action}</td>
                <td className="p-3">
                  {log.resource_type} {log.resource_id ? `(${log.resource_id.slice(0, 8)}...)` : ""}
                </td>
                <td className="p-3 font-mono">{log.admin_user_id.slice(0, 8)}...</td>
                <td className="p-3 font-mono text-[11px] max-w-md truncate">
                  {log.details || "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
