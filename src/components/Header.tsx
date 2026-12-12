import { Heart, Menu, Search, ShoppingBag, UserRound, X } from "lucide-react";
import { useState } from "react";
import { Link, NavLink } from "react-router";
import { defaultAdminRoute, hasStaffRole } from "../api/admin";
import { useShop } from "../state/shopContext";
import { useAuth } from "../state/auth";

const links = [
  ["Kanjeevaram", "/shop?category=bridal-kanjeevaram"],
  ["Banarasi", "/shop?category=banarasi-atelier"],
  ["Daylight Drapes", "/shop?category=daylight-drapes"],
  ["Collections", "/#collections"],
];

export function Header() {
  const [open, setOpen] = useState(false);
  const { cartCount, wishlist } = useShop();
  const { user } = useAuth();
  return (
    <header className="site-header">
      <div className="header-inner">
        <button
          className="icon-button mobile-menu"
          onClick={() => setOpen(!open)}
          aria-label="Toggle menu"
        >
          {open ? <X /> : <Menu />}
        </button>
        <Link to="/" className="wordmark" aria-label="Vael Saree Atelier home">
          VAEL<span>SAREE ATELIER</span>
        </Link>
        <nav className={open ? "main-nav open" : "main-nav"} aria-label="Primary navigation">
          {links.map(([label, href]) => (
            <NavLink key={label} to={href} onClick={() => setOpen(false)}>
              {label}
            </NavLink>
          ))}
          <NavLink
            to="/shop?category=cocktail-organza"
            className="sale-link"
            onClick={() => setOpen(false)}
          >
            Bridal & Organza
          </NavLink>
          {hasStaffRole(user?.roles) && (
            <NavLink to={defaultAdminRoute(user?.roles)} onClick={() => setOpen(false)}>
              Admin
            </NavLink>
          )}
        </nav>
        <div className="header-actions">
          <Link to="/shop" aria-label="Search sarees">
            <Search />
          </Link>
          <Link
            to={
              user
                ? hasStaffRole(user.roles)
                  ? defaultAdminRoute(user.roles)
                  : "/account"
                : "/login"
            }
            aria-label={
              user ? (hasStaffRole(user.roles) ? "Admin Dashboard" : "Account") : "Sign in"
            }
          >
            <UserRound />
          </Link>
          <Link to="/wishlist" aria-label={`Wishlist with ${wishlist.length} sarees`}>
            <Heart />
            {wishlist.length > 0 && <span>{wishlist.length}</span>}
          </Link>
          <Link to="/cart" aria-label={`Bag with ${cartCount} sarees`}>
            <ShoppingBag />
            {cartCount > 0 && <span>{cartCount}</span>}
          </Link>
        </div>
      </div>
    </header>
  );
}
