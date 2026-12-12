import { createContext, useContext } from "react";
import type { Product } from "../data/catalog";

export type BagLineItem = {
  id: string;
  variantId?: string;
  product: Product;
  quantity: number;
  size: string;
  colour?: string;
  unitPrice: number;
  lineTotal: number;
  availableQuantity?: number;
};

export type ShopContextValue = {
  cart: BagLineItem[];
  wishlist: string[];
  cartCount: number;
  subtotal: number;
  taxTotal: number;
  shippingTotal: number;
  grandTotal: number;
  serverSynced: boolean;
  cartLoading: boolean;
  cartError: string;
  bagNotice: string;
  addToCart: (
    product: Product,
    size?: string,
    variantId?: string,
    quantity?: number,
  ) => Promise<void>;
  updateQuantity: (itemId: string, quantity: number) => Promise<void>;
  removeItem: (itemId: string) => Promise<void>;
  refreshCart: () => Promise<void>;
  mergeGuestCart: () => Promise<void>;
  toggleWishlist: (id: string) => Promise<void>;
};

export const ShopContext = createContext<ShopContextValue | null>(null);

export function useShop() {
  const value = useContext(ShopContext);
  if (!value) throw new Error("useShop must be used inside ShopProvider");
  return value;
}
