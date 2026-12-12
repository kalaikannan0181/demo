import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, ArrowUpRight, Eye, EyeOff, Shield, ShoppingBag } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from "react-router";
import { z } from "zod";
import { hasStaffRole, resolveRedirectForUser } from "../api/admin";
import { ApiError, apiRequest } from "../api/client";
import { useAuth } from "../state/auth";
import { useShop } from "../state/shopContext";

const password = z
  .string()
  .min(10, "Use at least 10 characters")
  .regex(/[A-Za-z]/, "Add a letter")
  .regex(/\d/, "Add a number");
const loginSchema = z.object({
  email: z.email("Enter a valid email"),
  password: z.string().min(1, "Enter your password"),
});
const registerSchema = z
  .object({
    full_name: z.string().min(2, "Enter your full name"),
    email: z.email("Enter a valid email"),
    phone: z.string().regex(/^\+?[1-9]\d{9,14}$/, "Enter a valid mobile number"),
    password,
    confirm_password: z.string(),
  })
  .refine((data) => data.password === data.confirm_password, {
    message: "Passwords do not match",
    path: ["confirm_password"],
  });
const forgotSchema = z.object({ email: z.email("Enter a valid email") });
const resetSchema = z
  .object({ password, confirm_password: z.string() })
  .refine((data) => data.password === data.confirm_password, {
    message: "Passwords do not match",
    path: ["confirm_password"],
  });

type LoginData = z.infer<typeof loginSchema>;
type RegisterData = z.infer<typeof registerSchema>;
type ForgotData = z.infer<typeof forgotSchema>;
type ResetData = z.infer<typeof resetSchema>;

function AuthLayout({
  eyebrow,
  title,
  children,
}: {
  eyebrow: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="auth-page">
      <div className="auth-image">
        <img src="/images/real-auth-editorial.jpg" alt="VAEL Saree Atelier heritage editorial" />
        <Link to="/">
          <ArrowLeft /> Return to VAEL
        </Link>
      </div>
      <div className="auth-panel">
        <Link className="auth-wordmark" to="/">
          VAEL
        </Link>
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        {children}
      </div>
    </div>
  );
}

function FormError({ message }: { message?: string }) {
  return message ? (
    <p className="form-error" role="alert">
      {message}
    </p>
  ) : null;
}

export function LoginPage() {
  const { user, login } = useAuth();
  const { mergeGuestCart } = useShop();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState("");
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginData>({ resolver: zodResolver(loginSchema) });

  if (user) return <Navigate to={resolveRedirectForUser(user, from)} replace />;

  const submit = handleSubmit(async (data) => {
    setServerError("");
    try {
      const signedIn = await login(data);
      if (!hasStaffRole(signedIn.roles)) {
        await mergeGuestCart();
      }
      navigate(resolveRedirectForUser(signedIn, from), { replace: true });
    } catch (error) {
      setServerError(error instanceof ApiError ? error.message : "Unable to sign in");
    }
  });

  return (
    <AuthLayout eyebrow="VAEL ACCOUNT PORTAL" title="Choose your portal.">
      <div className="role-portal-grid" role="region" aria-label="Account portal selection">
        <div className="role-portal-card active">
          <div className="role-portal-head">
            <ShoppingBag className="w-4 h-4" />
            <span>Customer Login</span>
          </div>
          <p>Shop sarees, manage your profile, wishlist and orders.</p>
          <span className="role-portal-tag">Active below · /login</span>
        </div>

        <Link to="/admin/login" className="role-portal-card admin-card">
          <div className="role-portal-head">
            <Shield className="w-4 h-4" />
            <span>Admin Login</span>
          </div>
          <p>Authorized store administrators can manage the VAEL fashion store.</p>
          <span className="role-portal-action">
            Open Admin Portal <ArrowUpRight />
          </span>
        </Link>
      </div>

      <form className="auth-form" onSubmit={submit}>
        <label>
          Email address
          <input type="email" autoComplete="email" {...register("email")} />
        </label>
        <FormError message={errors.email?.message} />
        <label>
          Password
          <div className="password-field">
            <input
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              {...register("password")}
            />
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              aria-label={showPassword ? "Hide password" : "Show password"}
            >
              {showPassword ? <EyeOff /> : <Eye />}
            </button>
          </div>
        </label>
        <FormError message={errors.password?.message} />
        <FormError message={serverError} />
        <button className="button dark full" disabled={isSubmitting}>
          {isSubmitting ? "Signing in…" : "Sign in"} <ArrowUpRight />
        </button>
        <div className="auth-links-row">
          <Link className="form-link" to="/forgot-password">
            Forgot your password?
          </Link>
          <Link className="form-link" to="/shop">
            Continue shopping
          </Link>
        </div>
      </form>
      <p className="auth-switch">
        New to VAEL? <Link to="/register">Create an account</Link>
      </p>
    </AuthLayout>
  );
}

export function RegisterPage() {
  const { user, register: createAccount } = useAuth();
  const { mergeGuestCart } = useShop();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  const [serverError, setServerError] = useState("");
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterData>({ resolver: zodResolver(registerSchema) });
  if (user) return <Navigate to={resolveRedirectForUser(user, from)} replace />;
  const submit = handleSubmit(async (data) => {
    setServerError("");
    try {
      const created = await createAccount(data);
      await mergeGuestCart();
      navigate(resolveRedirectForUser(created, from), { replace: true });
    } catch (error) {
      setServerError(error instanceof ApiError ? error.message : "Unable to create account");
    }
  });
  return (
    <AuthLayout eyebrow="JOIN THE PRIVATE CLIENT LIST" title="Create your account.">
      <form className="auth-form" onSubmit={submit}>
        <label>
          Full name
          <input autoComplete="name" {...register("full_name")} />
        </label>
        <FormError message={errors.full_name?.message} />
        <label>
          Email address
          <input type="email" autoComplete="email" {...register("email")} />
        </label>
        <FormError message={errors.email?.message} />
        <label>
          Mobile number
          <input type="tel" autoComplete="tel" placeholder="+91…" {...register("phone")} />
        </label>
        <FormError message={errors.phone?.message} />
        <div className="form-pair">
          <label>
            Password
            <input type="password" autoComplete="new-password" {...register("password")} />
          </label>
          <label>
            Confirm password
            <input type="password" autoComplete="new-password" {...register("confirm_password")} />
          </label>
        </div>
        <FormError message={errors.password?.message || errors.confirm_password?.message} />
        <FormError message={serverError} />
        <button className="button dark full" disabled={isSubmitting}>
          {isSubmitting ? "Creating account…" : "Create account"} <ArrowUpRight />
        </button>
      </form>
      <p className="auth-switch">
        Already registered? <Link to="/login">Sign in</Link>
      </p>
    </AuthLayout>
  );
}

export function ForgotPasswordPage() {
  const [message, setMessage] = useState("");
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotData>({ resolver: zodResolver(forgotSchema) });
  return (
    <AuthLayout eyebrow="ACCOUNT RECOVERY" title="Reset your password.">
      <p className="auth-intro">
        Enter your account email. If it matches an active account, we’ll send a secure one-time
        link.
      </p>
      <form
        className="auth-form"
        onSubmit={handleSubmit(async (data) => {
          const result = await apiRequest<{ message: string }>("/auth/forgot-password", {
            method: "POST",
            body: JSON.stringify(data),
          });
          setMessage(result.message);
        })}
      >
        <label>
          Email address
          <input type="email" {...register("email")} />
        </label>
        <FormError message={errors.email?.message} />
        {message && <p className="form-success">{message}</p>}
        <button className="button dark full" disabled={isSubmitting}>
          Send reset link <ArrowUpRight />
        </button>
      </form>
    </AuthLayout>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [message, setMessage] = useState("");
  const [serverError, setServerError] = useState("");
  const token = params.get("token") || "";
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ResetData>({ resolver: zodResolver(resetSchema) });
  return (
    <AuthLayout eyebrow="SECURE RESET" title="Choose a new password.">
      <form
        className="auth-form"
        onSubmit={handleSubmit(async (data) => {
          try {
            const result = await apiRequest<{ message: string }>("/auth/reset-password", {
              method: "POST",
              body: JSON.stringify({ ...data, token }),
            });
            setMessage(result.message);
            window.setTimeout(() => navigate("/login"), 1200);
          } catch (error) {
            setServerError(error instanceof ApiError ? error.message : "Unable to reset password");
          }
        })}
      >
        <label>
          New password
          <input type="password" {...register("password")} />
        </label>
        <FormError message={errors.password?.message} />
        <label>
          Confirm new password
          <input type="password" {...register("confirm_password")} />
        </label>
        <FormError message={errors.confirm_password?.message} />
        <FormError message={serverError} />
        {message && <p className="form-success">{message}</p>}
        <button className="button dark full" disabled={isSubmitting || !token}>
          Save new password <ArrowUpRight />
        </button>
      </form>
    </AuthLayout>
  );
}
