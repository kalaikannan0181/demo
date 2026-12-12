import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Minus, Plus, ShoppingBag, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { fetchProducts } from "../api/commerce";
import { AuthModal } from "../components/AuthModal";
import { ProductCard } from "../components/ProductCard";
import { formatPrice, products } from "../data/catalog";
import { useAuth } from "../state/auth";
import { useShop } from "../state/shopContext";

export function SimplePage({ type }: { type: "cart" | "wishlist" | "account" | "not-found" }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [authOpen, setAuthOpen] = useState(false);
  const {
    cart,
    wishlist,
    subtotal,
    taxTotal,
    shippingTotal,
    grandTotal,
    cartLoading,
    cartError,
    updateQuantity,
    removeItem,
    addToCart,
    toggleWishlist,
    refreshCart,
    bagNotice,
  } = useShop();

  const liveProductsQuery = useQuery({
    queryKey: ["products", "home"],
    queryFn: () => fetchProducts({}),
    enabled: type === "wishlist",
    retry: false,
  });

  if (type === "cart") {
    return (
      <div className="simple-page">
        <p className="eyebrow">YOUR SELECTION</p>
        <h1>Shopping bag</h1>
        {bagNotice && <p className="form-success">{bagNotice}</p>}
        {cartError && (
          <div
            className="form-error"
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: 12,
            }}
          >
            <span>{cartError}</span>
            <button type="button" className="form-link" onClick={() => void refreshCart()}>
              Retry
            </button>
          </div>
        )}
        {cartLoading && !cart.length ? (
          <p className="reviews-empty">Loading your shopping bag…</p>
        ) : cart.length ? (
          <>
            <div className="bag-list">
              {cart.map((item) => (
                <div key={item.id}>
                  <img src={item.product.image} alt={item.product.alt} />
                  <div>
                    <Link to={`/product/${item.product.slug}`}>
                      <strong>{item.product.name}</strong>
                    </Link>
                    <span>
                      {item.size} · {item.colour || item.product.colours[0]}
                      {typeof item.availableQuantity === "number" && item.availableQuantity <= 3
                        ? ` · Only ${item.availableQuantity} left`
                        : ""}
                    </span>
                    <div className="bag-qty">
                      <button
                        type="button"
                        onClick={() => void updateQuantity(item.id, item.quantity - 1)}
                        aria-label="Decrease quantity"
                      >
                        <Minus size={12} />
                      </button>
                      <span>{item.quantity}</span>
                      <button
                        type="button"
                        onClick={() => void updateQuantity(item.id, item.quantity + 1)}
                        aria-label="Increase quantity"
                      >
                        <Plus size={12} />
                      </button>
                      <button
                        type="button"
                        className="bag-remove"
                        onClick={() => void removeItem(item.id)}
                        aria-label="Remove saree"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </div>
                  <b>{formatPrice(item.lineTotal)}</b>
                </div>
              ))}
            </div>
            <div className="bag-summary">
              <div>
                <span>Subtotal</span>
                <span>{formatPrice(subtotal)}</span>
              </div>
              <div>
                <span>Estimated GST</span>
                <span>{formatPrice(taxTotal)}</span>
              </div>
              <div>
                <span>Insured Courier</span>
                <span>{shippingTotal === 0 ? "Complimentary" : formatPrice(shippingTotal)}</span>
              </div>
              <div className="bag-total">
                <span>Total</span>
                <strong>{formatPrice(grandTotal)}</strong>
              </div>
            </div>
            <button
              type="button"
              className="button dark full"
              onClick={() => {
                if (user) navigate("/checkout");
                else setAuthOpen(true);
              }}
            >
              Proceed to checkout <ArrowUpRight />
            </button>
            <AuthModal
              open={authOpen}
              onClose={() => setAuthOpen(false)}
              onAuthenticated={() => {
                setAuthOpen(false);
                navigate("/checkout");
              }}
            />
          </>
        ) : (
          <Empty copy="Your shopping bag is waiting for a considered weave." />
        )}
      </div>
    );
  }

  if (type === "wishlist") {
    const livePool = liveProductsQuery.data?.length ? liveProductsQuery.data : products;
    const savedProducts = livePool.filter(
      (p) => wishlist.includes(p.id) || wishlist.includes(p.slug),
    );
    return (
      <div className="simple-page">
        <p className="eyebrow">SAVED FOR LATER</p>
        <h1>Your wishlist</h1>
        {bagNotice && <p className="form-success">{bagNotice}</p>}
        {liveProductsQuery.isLoading && !savedProducts.length ? (
          <p className="reviews-empty">Loading saved sarees…</p>
        ) : savedProducts.length ? (
          <div className="product-grid" style={{ padding: 0 }}>
            {savedProducts.map((item) => (
              <div key={item.id} className="space-y-2">
                <ProductCard product={item} />
                <button
                  type="button"
                  className="button dark full"
                  onClick={async () => {
                    await addToCart(item, item.sizes[0], item.variants?.[0]?.id, 1);
                    if (user) await toggleWishlist(item.slug);
                    navigate("/cart");
                  }}
                >
                  <ShoppingBag size={14} /> Move to shopping bag
                </button>
              </div>
            ))}
          </div>
        ) : (
          <Empty copy="Keep a private edit of sarees you love." />
        )}
      </div>
    );
  }

  if (type === "account")
    return (
      <div className="simple-page">
        <p className="eyebrow">PRIVATE CLIENT</p>
        <h1>Your account</h1>
        <p>Manage your saved addresses, profile details, and saree orders.</p>
        <Link className="button dark" to="/account">
          Go to account <ArrowUpRight />
        </Link>
      </div>
    );

  return (
    <div className="simple-page">
      <p className="eyebrow">404</p>
      <h1>Outside the archive.</h1>
      <Empty copy="The page you were looking for has moved." />
    </div>
  );
}

function Empty({ copy }: { copy: string }) {
  return (
    <div className="empty-state">
      <p>{copy}</p>
      <Link to="/shop">
        Explore the saree collection <ArrowUpRight />
      </Link>
    </div>
  );
}
