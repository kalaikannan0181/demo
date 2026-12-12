import { createBrowserRouter, Navigate } from "react-router";
import { AdminLayout } from "../components/admin/AdminLayout";
import { ProtectedRoute } from "../components/ProtectedRoute";
import { AccountPage } from "../pages/Account";
import {
  AdminCategoriesPage,
  AdminCollectionsPage,
  AdminCouponsPage,
  AdminHomepagePage,
  AdminInventoryPage,
} from "../pages/admin/AdminCatalogOpsPages";
import { AdminLoginPage } from "../pages/admin/AdminLoginPage";
import {
  AdminCustomerDetailPage,
  AdminCustomersPage,
  AdminOrderDetailPage,
  AdminOrdersPage,
  AdminPaymentsPage,
  AdminRefundsPage,
  AdminShipmentsPage,
} from "../pages/admin/AdminOrdersOpsPages";
import { AdminOverviewPage } from "../pages/admin/AdminOverviewPage";
import {
  AdminImagesStudioPage,
  AdminPricingPage,
  AdminProductFormPage,
  AdminProductsListPage,
} from "../pages/admin/AdminProductsPages";
import {
  AdminActivityLogsPage,
  AdminNotificationsPage,
  AdminReportsPage,
  AdminReviewsPage,
  AdminSettingsPage,
  AdminStaffPage,
} from "../pages/admin/AdminSystemPages";
import { ForgotPasswordPage, LoginPage, RegisterPage, ResetPasswordPage } from "../pages/AuthPages";
import { CheckoutPage } from "../pages/Checkout";
import { Home } from "../pages/Home";
import { ProductDetail } from "../pages/ProductDetail";
import { Root } from "../pages/Root";
import { Shop } from "../pages/Shop";
import { SimplePage } from "../pages/SimplePage";

export const router = createBrowserRouter([
  { path: "/admin/login", Component: AdminLoginPage },
  {
    path: "/admin",
    Component: AdminLayout,
    children: [
      { index: true, element: <Navigate to="/admin/dashboard" replace /> },
      { path: "dashboard", Component: AdminOverviewPage },
      { path: "products", Component: AdminProductsListPage },
      { path: "products/new", Component: AdminProductFormPage },
      { path: "products/:id/edit", Component: AdminProductFormPage },
      { path: "media", Component: AdminImagesStudioPage },
      { path: "images", Component: AdminImagesStudioPage },
      { path: "pricing", Component: AdminPricingPage },
      { path: "categories", Component: AdminCategoriesPage },
      { path: "collections", Component: AdminCollectionsPage },
      { path: "inventory", Component: AdminInventoryPage },
      { path: "orders", Component: AdminOrdersPage },
      { path: "orders/:id", Component: AdminOrderDetailPage },
      { path: "customers", Component: AdminCustomersPage },
      { path: "customers/:id", Component: AdminCustomerDetailPage },
      { path: "payments", Component: AdminPaymentsPage },
      { path: "refunds", Component: AdminRefundsPage },
      { path: "coupons", Component: AdminCouponsPage },
      { path: "reviews", Component: AdminReviewsPage },
      { path: "shipments", Component: AdminShipmentsPage },
      { path: "homepage", Component: AdminHomepagePage },
      { path: "reports", Component: AdminReportsPage },
      { path: "notifications", Component: AdminNotificationsPage },
      { path: "staff", Component: AdminStaffPage },
      { path: "settings", Component: AdminSettingsPage },
      { path: "activity-logs", Component: AdminActivityLogsPage },
    ],
  },
  {
    path: "/",
    Component: Root,
    children: [
      { index: true, Component: Home },
      { path: "shop", Component: Shop },
      { path: "product/:productId", Component: ProductDetail },
      { path: "cart", element: <SimplePage type="cart" /> },
      { path: "checkout", Component: CheckoutPage },
      { path: "wishlist", element: <SimplePage type="wishlist" /> },
      { path: "login", Component: LoginPage },
      { path: "register", Component: RegisterPage },
      { path: "forgot-password", Component: ForgotPasswordPage },
      { path: "reset-password", Component: ResetPasswordPage },
      {
        path: "account",
        element: (
          <ProtectedRoute>
            <AccountPage />
          </ProtectedRoute>
        ),
      },
      {
        path: "account/orders",
        element: (
          <ProtectedRoute>
            <AccountPage />
          </ProtectedRoute>
        ),
      },
      {
        path: "account/addresses",
        element: (
          <ProtectedRoute>
            <AccountPage />
          </ProtectedRoute>
        ),
      },
      {
        path: "account/wishlist",
        element: (
          <ProtectedRoute>
            <SimplePage type="wishlist" />
          </ProtectedRoute>
        ),
      },
      { path: "*", element: <SimplePage type="not-found" /> },
    ],
  },
]);
