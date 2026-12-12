import { Navigate, useLocation } from "react-router";
import { defaultAdminRoute, hasStaffRole } from "../api/admin";
import { useAuth } from "../state/auth";

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="auth-loading">Checking your private account…</div>;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (hasStaffRole(user.roles)) {
    return <Navigate to={defaultAdminRoute(user.roles)} replace />;
  }
  return children;
}
