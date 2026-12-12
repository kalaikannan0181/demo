import { Eye, EyeOff, Lock, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { ApiError } from "../api/client";
import { useAuth } from "../state/auth";
import { useShop } from "../state/shopContext";

type AuthModalProps = {
  open: boolean;
  onClose: () => void;
  onAuthenticated: () => void;
  headline?: string;
};

export function AuthModal({
  open,
  onClose,
  onAuthenticated,
  headline = "Sign in to complete your saree order",
}: AuthModalProps) {
  const { login, register } = useAuth();
  const { mergeGuestCart } = useShop();

  const [tab, setTab] = useState<"login" | "register">("login");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  // Login fields
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");

  // Registration fields
  const [fullName, setFullName] = useState("");
  const [regEmail, setRegEmail] = useState("");
  const [phone, setPhone] = useState("+91");
  const [regPassword, setRegPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  if (!open) return null;

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login({ email: loginEmail, password: loginPassword, remember_me: rememberMe });
      await mergeGuestCart();
      onAuthenticated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invalid email or password.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (regPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await register({
        full_name: fullName,
        email: regEmail,
        phone,
        password: regPassword,
        confirm_password: confirmPassword,
      });
      await mergeGuestCart();
      onAuthenticated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create account.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-[#1E2A32]/65 backdrop-blur-xs flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Client sign in or registration"
    >
      <div className="max-w-md w-full bg-[#FAF8F4] border border-[#D8D2C4] p-7 shadow-2xl relative text-[#1E2A32]">
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 p-1.5 border border-[#D8D2C4] bg-white hover:border-[#8C6B38]"
          aria-label="Close popup"
        >
          <X className="w-4 h-4" />
        </button>

        <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-[#8C6B38]">
          VAEL PRIVATE CLIENT
        </p>
        <h2 className="font-serif text-2xl text-[#1E2A32] mt-1 pr-8">{headline}</h2>
        <p className="text-xs text-[#1E2A32]/70 mt-1">
          Your selected saree, size, colour, and shopping bag are safely preserved.
        </p>

        <div className="grid grid-cols-2 border border-[#D8D2C4] bg-white mt-5">
          <button
            type="button"
            onClick={() => {
              setTab("login");
              setError("");
            }}
            className={`py-2.5 text-xs font-semibold uppercase tracking-wider ${
              tab === "login" ? "bg-[#1E2A32] text-white" : "text-[#1E2A32]"
            }`}
          >
            Login
          </button>
          <button
            type="button"
            onClick={() => {
              setTab("register");
              setError("");
            }}
            className={`py-2.5 text-xs font-semibold uppercase tracking-wider ${
              tab === "register" ? "bg-[#1E2A32] text-white" : "text-[#1E2A32]"
            }`}
          >
            Create Account
          </button>
        </div>

        {error && (
          <div className="mt-4 p-3 bg-red-50 border border-red-200 text-red-800 text-xs">
            {error}
          </div>
        )}

        {tab === "login" ? (
          <form onSubmit={handleLogin} className="mt-4 space-y-3.5">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider mb-1">
                Email Address
              </label>
              <input
                type="email"
                required
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full px-3 py-2 bg-white border border-[#D8D2C4] text-sm focus:outline-none focus:border-[#8C6B38]"
              />
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider mb-1">
                Password
              </label>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  required
                  value={loginPassword}
                  onChange={(e) => setLoginPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full px-3 py-2 pr-10 bg-white border border-[#D8D2C4] text-sm focus:outline-none focus:border-[#8C6B38]"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#1E2A32]/65"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between text-xs">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                />
                Remember me
              </label>
              <Link
                to="/forgot-password"
                onClick={onClose}
                className="text-[#8C6B38] hover:underline"
              >
                Forgot password?
              </Link>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-wider flex items-center justify-center gap-2 disabled:opacity-60"
            >
              <Lock className="w-3.5 h-3.5" />
              {submitting ? "Signing in..." : "Login & Continue Checkout"}
            </button>
          </form>
        ) : (
          <form onSubmit={handleRegister} className="mt-4 space-y-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider mb-1">
                Full Name
              </label>
              <input
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Ananya Krishnan"
                className="w-full px-3 py-2 bg-white border border-[#D8D2C4] text-sm"
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider mb-1">
                  Email
                </label>
                <input
                  type="email"
                  required
                  value={regEmail}
                  onChange={(e) => setRegEmail(e.target.value)}
                  placeholder="ananya@example.com"
                  className="w-full px-3 py-2 bg-white border border-[#D8D2C4] text-sm"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider mb-1">
                  Mobile Number
                </label>
                <input
                  required
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+919876543210"
                  className="w-full px-3 py-2 bg-white border border-[#D8D2C4] text-sm"
                />
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider mb-1">
                  Password
                </label>
                <input
                  type="password"
                  required
                  minLength={10}
                  value={regPassword}
                  onChange={(e) => setRegPassword(e.target.value)}
                  placeholder="10+ chars"
                  className="w-full px-3 py-2 bg-white border border-[#D8D2C4] text-sm"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider mb-1">
                  Confirm Password
                </label>
                <input
                  type="password"
                  required
                  minLength={10}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Repeat password"
                  className="w-full px-3 py-2 bg-white border border-[#D8D2C4] text-sm"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-wider disabled:opacity-60"
            >
              {submitting ? "Creating account..." : "Create Account & Checkout"}
            </button>
          </form>
        )}

        <button
          type="button"
          onClick={onClose}
          className="mt-4 w-full py-2 border border-[#D8D2C4] bg-white text-xs text-[#1E2A32] hover:bg-[#FAF8F4]"
        >
          Continue Shopping
        </button>
      </div>
    </div>
  );
}
