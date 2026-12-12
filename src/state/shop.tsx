import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import {
  addServerCartItem,
  addServerWishlistItem,
  fetchProductBySlug,
  fetchServerCart,
  fetchServerWishlist,
  mergeServerCart,
  removeServerCartItem,
  removeServerWishlistItem,
  updateServerCartItem,
  type ApiCart,
} from "../api/commerce";
import { products as localProducts, type Product } from "../data/catalog";
import { useAuth } from "./auth";
import { ShopContext, type BagLineItem, type ShopContextValue } from "./shopContext";

function apiCartToBag(apiCart: ApiCart): BagLineItem[] {
  return apiCart.items.map((item) => {
    const localMatch = localProducts.find((p) => p.slug === item.product_slug);
    const product: Product = localMatch || {
      id: item.product_slug,
      slug: item.product_slug,
      name: item.product_name,
      category: item.category_name,
      categorySlug: "",
      price: Number(item.unit_price),
      originalPrice: Number(item.original_price),
      image: item.image_url,
      alt: item.product_name,
      description: "",
      weave: item.category_name,
      sizes: [item.size],
      colours: [item.colour],
    };
    return {
      id: item.id,
      variantId: item.variant_id,
      product,
      quantity: item.quantity,
      size: item.size,
      colour: item.colour,
      unitPrice: Number(item.unit_price),
      lineTotal: Number(item.line_total),
      availableQuantity: item.available_quantity,
    };
  });
}

export function ShopProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [localCart, setLocalCart] = useState<BagLineItem[]>(() => {
    try {
      return JSON.parse(localStorage.getItem("vael-cart") || "[]");
    } catch {
      return [];
    }
  });
  const [serverCart, setServerCart] = useState<ApiCart | null>(null);
  const [cartLoading, setCartLoading] = useState(false);
  const [cartError, setCartError] = useState("");
  const [bagNotice, setBagNotice] = useState("");
  const [wishlist, setWishlist] = useState<string[]>(() => {
    try {
      return JSON.parse(localStorage.getItem("vael-wishlist") || "[]");
    } catch {
      return [];
    }
  });

  useEffect(() => localStorage.setItem("vael-cart", JSON.stringify(localCart)), [localCart]);
  useEffect(() => localStorage.setItem("vael-wishlist", JSON.stringify(wishlist)), [wishlist]);

  const refreshCart = useCallback(async () => {
    setCartLoading(true);
    setCartError("");
    try {
      const apiCart = await fetchServerCart();
      setServerCart(apiCart);
    } catch (err) {
      setServerCart(null);
      if (user) {
        setCartError(err instanceof Error ? err.message : "Could not load your shopping bag.");
      }
    } finally {
      setCartLoading(false);
    }
  }, [user]);

  const refreshWishlist = useCallback(async () => {
    if (!user) return;
    try {
      const apiWl = await fetchServerWishlist();
      const serverSlugs = apiWl.items.map((item) => item.product.slug);
      const guestUnsynced = wishlist.filter((slug) => !serverSlugs.includes(slug));
      for (const slug of guestUnsynced) {
        await addServerWishlistItem(slug).catch(() => null);
      }
      const synced = guestUnsynced.length ? await fetchServerWishlist() : apiWl;
      setWishlist(synced.items.map((item) => item.product.slug));
    } catch {
      // Keep local wishlist if offline
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  useEffect(() => {
    if (!user) {
      setServerCart(null);
    }
    void refreshCart();
  }, [user, refreshCart]);

  useEffect(() => {
    void refreshWishlist();
  }, [refreshWishlist]);

  const mergeGuestCart = useCallback(async () => {
    try {
      const resolvedItems: Array<{ variant_id: string; quantity: number }> = [];
      for (const item of localCart) {
        let vId = item.variantId;
        if (!vId) {
          const live = await fetchProductBySlug(item.product.slug).catch(() => null);
          vId = live?.variants?.find((v) => v.size === item.size)?.id || live?.variants?.[0]?.id;
        }
        if (vId) resolvedItems.push({ variant_id: vId, quantity: item.quantity });
      }
      const merged = await mergeServerCart(resolvedItems);
      setServerCart(merged);
      setLocalCart([]);
    } catch {
      await refreshCart();
    }
  }, [localCart, refreshCart]);

  const addToCart = useCallback(
    async (product: Product, size = product.sizes[0], variantId?: string, quantity = 1) => {
      setBagNotice("");
      setCartError("");
      let resolvedVariantId = variantId || product.variants?.find((v) => v.size === size)?.id;
      if (!resolvedVariantId) {
        try {
          const liveProduct = await fetchProductBySlug(product.slug);
          resolvedVariantId =
            liveProduct.variants?.find((v) => v.size === size)?.id || liveProduct.variants?.[0]?.id;
        } catch {
          resolvedVariantId = undefined;
        }
      }
      if (resolvedVariantId) {
        try {
          const updated = await addServerCartItem(resolvedVariantId, quantity);
          setServerCart(updated);
          setBagNotice(`${product.name} added to your bag.`);
          return;
        } catch (err) {
          const msg = err instanceof Error ? err.message : "Could not add piece to server bag.";
          setBagNotice(msg);
          setCartError(msg);
          if (serverCart || user) return;
        }
      }
      setLocalCart((current) => {
        const key = `${product.id}::${size}`;
        const match = current.find((item) => item.id === key);
        if (match) {
          return current.map((item) =>
            item.id === key
              ? {
                  ...item,
                  quantity: item.quantity + quantity,
                  lineTotal: (item.quantity + quantity) * item.unitPrice,
                }
              : item,
          );
        }
        return [
          ...current,
          {
            id: key,
            variantId: resolvedVariantId,
            product,
            quantity,
            size,
            colour: product.colours[0],
            unitPrice: product.price,
            lineTotal: product.price * quantity,
          },
        ];
      });
      setBagNotice(`${product.name} added to your bag.`);
    },
    [serverCart, user],
  );

  const updateQuantity = useCallback(
    async (itemId: string, quantity: number) => {
      setBagNotice("");
      setCartError("");
      if (serverCart) {
        try {
          const updated =
            quantity <= 0
              ? await removeServerCartItem(itemId)
              : await updateServerCartItem(itemId, quantity);
          setServerCart(updated);
        } catch (err) {
          const msg = err instanceof Error ? err.message : "Unable to update quantity.";
          setBagNotice(msg);
          setCartError(msg);
        }
        return;
      }
      setLocalCart((current) =>
        quantity <= 0
          ? current.filter((item) => item.id !== itemId)
          : current.map((item) =>
              item.id === itemId
                ? { ...item, quantity, lineTotal: quantity * item.unitPrice }
                : item,
            ),
      );
    },
    [serverCart],
  );

  const removeItem = useCallback(
    async (itemId: string) => {
      await updateQuantity(itemId, 0);
    },
    [updateQuantity],
  );

  const toggleWishlist = useCallback(
    async (id: string) => {
      const exists = wishlist.includes(id);
      setWishlist((current) => (exists ? current.filter((item) => item !== id) : [...current, id]));
      if (user) {
        try {
          const updated = exists
            ? await removeServerWishlistItem(id)
            : await addServerWishlistItem(id);
          setWishlist(updated.items.map((item) => item.product.slug));
        } catch {
          // Keep optimistic local state if network error
        }
      }
    },
    [user, wishlist],
  );

  const value = useMemo<ShopContextValue>(() => {
    if (serverCart) {
      const items = apiCartToBag(serverCart);
      return {
        cart: items,
        wishlist,
        cartCount: serverCart.item_count,
        subtotal: Number(serverCart.subtotal),
        taxTotal: Number(serverCart.tax_total),
        shippingTotal: Number(serverCart.shipping_total),
        grandTotal: Number(serverCart.grand_total),
        serverSynced: true,
        cartLoading,
        cartError,
        bagNotice,
        addToCart,
        updateQuantity,
        removeItem,
        refreshCart,
        mergeGuestCart,
        toggleWishlist,
      };
    }

    const subtotal = localCart.reduce((sum, item) => sum + item.lineTotal, 0);
    const taxTotal = Math.round(subtotal * 0.05);
    const shippingTotal = subtotal === 0 || subtotal >= 10000 ? 0 : 250;
    return {
      cart: localCart,
      wishlist,
      cartCount: localCart.reduce((sum, item) => sum + item.quantity, 0),
      subtotal,
      taxTotal,
      shippingTotal,
      grandTotal: subtotal + taxTotal + shippingTotal,
      serverSynced: false,
      cartLoading,
      cartError,
      bagNotice,
      addToCart,
      updateQuantity,
      removeItem,
      refreshCart,
      mergeGuestCart,
      toggleWishlist,
    };
  }, [
    serverCart,
    localCart,
    wishlist,
    cartLoading,
    cartError,
    bagNotice,
    addToCart,
    updateQuantity,
    removeItem,
    refreshCart,
    mergeGuestCart,
    toggleWishlist,
  ]);

  return <ShopContext.Provider value={value}>{children}</ShopContext.Provider>;
}
