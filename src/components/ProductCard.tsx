import { Heart, Plus } from "lucide-react";
import { Link } from "react-router";
import { formatPrice, type Product } from "../data/catalog";
import { useShop } from "../state/shopContext";
import { AutoVideo } from "./AutoVideo";
import { handleImageError } from "./mediaFallback";

export function ProductCard({ product }: { product: Product }) {
  const { addToCart, toggleWishlist, wishlist } = useShop();
  const saved = wishlist.includes(product.id) || wishlist.includes(product.slug);
  const videoUrl = product.video || product.media?.find((item) => item.mediaType === "video")?.url;

  return (
    <article className="product-card">
      <div className="product-image-wrap">
        <Link to={`/product/${product.slug}`} className="product-media-link">
          {videoUrl ? (
            <AutoVideo src={videoUrl} poster={product.image} className="product-image" />
          ) : (
            <img
              src={product.image}
              alt={product.alt}
              className="product-image"
              onError={handleImageError}
            />
          )}
          {product.badge && <span className="product-badge">{product.badge}</span>}
        </Link>
      </div>
      <button
        className={`heart-button ${saved ? "saved" : ""}`}
        onClick={() => void toggleWishlist(product.slug)}
        aria-label={saved ? "Remove from wishlist" : "Add to wishlist"}
      >
        <Heart fill={saved ? "currentColor" : "none"} />
      </button>
      <div className="product-copy">
        <div>
          <p>{product.category}</p>
          <Link to={`/product/${product.slug}`}>{product.name}</Link>
          <div className="price">
            <strong>{formatPrice(product.price)}</strong>
            <s>{formatPrice(product.originalPrice)}</s>
          </div>
        </div>
        <button onClick={() => void addToCart(product)} aria-label={`Add ${product.name} to bag`}>
          <Plus />
        </button>
      </div>
    </article>
  );
}
