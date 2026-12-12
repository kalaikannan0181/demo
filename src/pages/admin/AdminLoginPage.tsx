import { Eye, EyeOff, Lock, Shield } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router";
import { hasStaffRole, resolveRedirectForUser } from "../../api/admin";
import { ApiError } from "../../api/client";
import { useAuth } from "../../state/auth";

export function AdminLoginPage() {
  const { user, loading, login, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (!loading && user && hasStaffRole(user.roles)) {
    return <Navigate to={resolveRedirectForUser(user, from)} replace />;
  }

  if (!loading && user && !hasStaffRole(user.roles)) {
    return (
      <div className="min-h-screen bg-[#1E2A32] flex items-center justify-center p-4">
        <div className="max-w-md w-full bg-[#FAF8F4] border border-[#D8D2C4] p-8 shadow-xl text-[#1E2A32]">
          <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-[#8C6B38]">
            Unauthorized Access
          </p>
          <h1 className="font-serif text-3xl mt-1">Administrator Role Required</h1>
          <p className="mt-3 text-sm text-[#1E2A32]/75">
            Signed in as <strong>{user.email}</strong> (Customer). Ordinary customer accounts do not
            have access to the VAEL Management Console.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              to="/account"
              className="px-4 py-2.5 border border-[#D8D2C4] bg-white text-xs font-semibold uppercase tracking-wider"
            >
              Go to Customer Account
            </Link>
            <button
              type="button"
              onClick={async () => {
                await logout();
              }}
              className="px-4 py-2.5 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-wider"
            >
              Switch to Admin Account
            </button>
          </div>
        </div>
      </div>
    );
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const signedIn = await login({ email, password, remember_me: rememberMe });
      if (!hasStaffRole(signedIn.roles)) {
        await logout();
        setError("Unauthorized access: this account does not hold administrator privileges.");
        return;
      }
      navigate(resolveRedirectForUser(signedIn, from), { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 403) setError("Account disabled. Contact the VAEL Super Admin.");
        else if (err.status === 401) setError("Invalid email or password.");
        else setError(err.message);
      } else {
        setError("Server unavailable. Verify the FastAPI service is running.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#1E2A32] flex items-center justify-center p-4">
      <div className="max-w-md w-full bg-[#FAF8F4] border border-[#D8D2C4] p-8 shadow-xl">
        <div className="flex items-center justify-between border-b border-[#D8D2C4] pb-5">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-[#8C6B38]">
              VAEL Saree Atelier
            </p>
            <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Admin Portal</h1>
          </div>
          <div className="w-11 h-11 bg-[#1E2A32] text-[#FAF8F4] flex items-center justify-center">
            <Shield className="w-5 h-5" />
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          {error && (
            <div className="p-3 bg-red-50 border border-red-200 text-red-800 text-xs">{error}</div>
          )}

          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#1E2A32] mb-1.5">
              Administrator Email
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3.5 py-2.5 bg-white border border-[#D8D2C4] text-sm text-[#1E2A32] focus:outline-none focus:border-[#8C6B38]"
              placeholder="Enter administrator email"
            />
          </div>

          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#1E2A32] mb-1.5">
              Password
            </label>
            <div className="relative">
              <input
                type={showPassword ? "text" : "password"}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-3.5 py-2.5 pr-10 bg-white border border-[#D8D2C4] text-sm text-[#1E2A32] focus:outline-none focus:border-[#8C6B38]"
                placeholder="Enter executive password"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-[#1E2A32]/65"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between text-xs text-[#1E2A32]">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
              />
              Remember session
            </label>
            <Link to="/forgot-password" className="text-[#8C6B38] hover:underline">
              Forgot password?
            </Link>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-3 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-[0.16em] flex items-center justify-center gap-2 hover:opacity-95 disabled:opacity-60"
          >
            <Lock className="w-3.5 h-3.5" />
            {submitting ? "Authenticating..." : "Enter Management Console"}
          </button>
        </form>

        <div className="mt-6 pt-4 border-t border-[#D8D2C4] flex items-center justify-between text-xs text-[#1E2A32]/70">
          <span>Session protected by HttpOnly JWT + CSRF</span>
          <Link to="/" className="text-[#8C6B38] font-medium hover:underline">
            Storefront
          </Link>
        </div>
      </div>
    </div>
  );
}
