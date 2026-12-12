import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowUpRight, Heart, Play, ShoppingBag, Star } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { ApiError } from "../api/client";
import { fetchProductBySlug, fetchProductReviews, submitProductReview } from "../api/commerce";
import { AuthModal } from "../components/AuthModal";
import { AutoVideo } from "../components/AutoVideo";
import { handleImageError } from "../components/mediaFallback";
import { formatPrice, products } from "../data/catalog";
import { useAuth } from "../state/auth";
import { useShop } from "../state/shopContext";

export function ProductDetail() {
  const { productId } = useParams();
  const slug = productId || "";
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { addToCart, toggleWishlist, wishlist, bagNotice } = useShop();
  const [selectedQty, setSelectedQty] = useState(1);
  const [authModalOpen, setAuthModalOpen] = useState(false);

  const productQuery = useQuery({
    queryKey: ["product", slug],
    queryFn: () => fetchProductBySlug(slug),
    enabled: Boolean(slug),
    retry: false,
  });

  const reviewsQuery = useQuery({
    queryKey: ["reviews", slug],
    queryFn: () => fetchProductReviews(slug),
    enabled: Boolean(slug),
    retry: false,
  });

  const fallback = products.find((item) => item.id === slug || item.slug === slug);
  const product = productQuery.data || fallback;

  const [selectedSize, setSelectedSize] = useState("");
  const [selectedColour, setSelectedColour] = useState("");
  const [selectedMediaIdx, setSelectedMediaIdx] = useState<number | null>(null);
  const [rating, setRating] = useState(5);
  const [reviewTitle, setReviewTitle] = useState("");
  const [reviewBody, setReviewBody] = useState("");
  const [reviewStatus, setReviewStatus] = useState("");
  const [submittingReview, setSubmittingReview] = useState(false);

  if (productQuery.isLoading && !product) {
    return (
      <div className="simple-page">
        <p className="eyebrow">LOADING WEAVE</p>
        <h1>Preparing atelier details…</h1>
      </div>
    );
  }

  if (!product) {
    return (
      <div className="simple-page">
        <p className="eyebrow">CATALOGUE</p>
        <h1>{productQuery.isError ? "Unable to load this saree" : "Saree not found"}</h1>
        {productQuery.isError && (
          <button type="button" className="button dark" onClick={() => void productQuery.refetch()}>
            Retry
          </button>
        )}
        <Link to="/shop">Return to collection</Link>
      </div>
    );
  }

  const mediaList =
    product.media && product.media.length > 0
      ? product.media
      : [
          {
            id: "primary-img",
            mediaType: "image" as const,
            url: product.image,
            posterUrl: null,
            altText: product.alt,
            position: 0,
          },
          ...(product.video
            ? [
                {
                  id: "primary-vid",
                  mediaType: "video" as const,
                  url: product.video,
                  posterUrl: product.image,
                  altText: `${product.name} motion showcase`,
                  position: 1,
                },
              ]
            : []),
        ];

  const firstVideoIdx = mediaList.findIndex((m) => m.mediaType === "video");
  const resolvedIdx = selectedMediaIdx ?? (firstVideoIdx >= 0 ? firstVideoIdx : 0);
  const activeMedia = mediaList[resolvedIdx] || mediaList[0];

  const activeSize = selectedSize || product.sizes[0];
  const activeColour = selectedColour || product.colours[0] || "";
  const matchedVariant =
    product.variants?.find(
      (v) => v.size === activeSize && (!activeColour || v.colour === activeColour),
    ) ||
    product.variants?.find((v) => v.size === activeSize) ||
    product.variants?.[0];
  const displayPrice = matchedVariant?.priceOverride ?? product.price;
  const availableQty = matchedVariant?.availableQuantity;

  const handleBuyNow = async () => {
    if (!product) return;
    await addToCart(product, activeSize, matchedVariant?.id, selectedQty);
    if (user) {
      navigate("/checkout");
    } else {
      setAuthModalOpen(true);
    }
  };

  const handleAddWithQty = async () => {
    if (!product) return;
    await addToCart(product, activeSize, matchedVariant?.id, selectedQty);
  };
  const handleReviewSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setReviewStatus("");
    setSubmittingReview(true);
    try {
      await submitProductReview(product.slug, {
        rating,
        title: reviewTitle || undefined,
        body: reviewBody,
      });
      setReviewTitle("");
      setReviewBody("");
      setReviewStatus("Thank you — your review has been published.");
      await queryClient.invalidateQueries({ queryKey: ["reviews", slug] });
    } catch (err) {
      setReviewStatus(err instanceof ApiError ? err.message : "Could not submit review.");
    } finally {
      setSubmittingReview(false);
    }
  };

  return (
    <>
      <div className="product-detail">
        <Link to="/shop" className="back-link">
          <ArrowLeft /> All sarees
        </Link>
        <div className="detail-image">
          {activeMedia.mediaType === "video" ? (
            <AutoVideo
              src={activeMedia.url}
              poster={activeMedia.posterUrl || product.image}
              alt={activeMedia.altText}
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          ) : (
            <img src={activeMedia.url} alt={activeMedia.altText} onError={handleImageError} />
          )}

          {mediaList.length > 1 && (
            <div className="detail-thumbs">
              {mediaList.map((m, idx) => (
                <button
                  type="button"
                  key={m.id}
                  className={idx === resolvedIdx ? "active" : ""}
                  onClick={() => {
                    setSelectedMediaIdx(idx);
                  }}
                >
                  {m.mediaType === "video" ? (
                    <span className="thumb-video-badge">
                      <Play size={12} /> Video
                    </span>
                  ) : (
                    <img src={m.url} alt={m.altText} onError={handleImageError} />
                  )}
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="detail-copy">
          <p className="eyebrow">{product.weave}</p>
          <h1>{product.name}</h1>
          <div className="detail-price">
            <strong>{formatPrice(displayPrice)}</strong>
            <s>{formatPrice(product.originalPrice)}</s>
          </div>
          <p className="detail-description">{product.description}</p>
          <fieldset>
            <legend>Select drape finish</legend>
            <div className="drape-grid">
              {product.sizes.map((item) => (
                <button
                  type="button"
                  className={activeSize === item ? "active" : ""}
                  onClick={() => setSelectedSize(item)}
                  key={item}
                >
                  {item}
                </button>
              ))}
            </div>
          </fieldset>
          <p className="colour">
            Colour <strong>{activeColour}</strong>
            {typeof availableQty === "number" && (
              <>
                {" · "}
                <span>
                  {availableQty > 0
                    ? `${availableQty} ready to dispatch`
                    : "Currently out of stock"}
                </span>
              </>
            )}
          </p>
          {product.colours.length > 1 && (
            <div className="drape-grid" style={{ marginBottom: "14px" }}>
              {product.colours.map((col) => (
                <button
                  type="button"
                  key={col}
                  className={activeColour === col ? "active" : ""}
                  onClick={() => setSelectedColour(col)}
                >
                  {col}
                </button>
              ))}
            </div>
          )}
          <div className="flex items-center gap-3 my-2">
            <span className="text-xs uppercase tracking-wider">Quantity</span>
            <div className="inline-flex items-center border border-[#D8D2C4] bg-white">
              <button
                type="button"
                className="px-3 py-1 text-sm"
                onClick={() => setSelectedQty((q) => Math.max(1, q - 1))}
                aria-label="Decrease quantity"
              >
                −
              </button>
              <span className="px-3 py-1 text-xs font-semibold">{selectedQty}</span>
              <button
                type="button"
                className="px-3 py-1 text-sm"
                onClick={() =>
                  setSelectedQty((q) =>
                    typeof availableQty === "number"
                      ? Math.min(Math.max(1, availableQty), q + 1)
                      : q + 1,
                  )
                }
                aria-label="Increase quantity"
              >
                +
              </button>
            </div>
          </div>
          <div className="flex flex-col sm:flex-row gap-3">
            <button
              type="button"
              className="button dark full"
              disabled={availableQty === 0}
              onClick={() => void handleAddWithQty()}
            >
              <ShoppingBag />
              {availableQty === 0 ? "Out of stock" : "Add to shopping bag"}
            </button>
            <button
              type="button"
              className="button full bg-[#8C6B38] text-white hover:opacity-95 disabled:opacity-50"
              disabled={availableQty === 0}
              onClick={() => void handleBuyNow()}
            >
              Buy Now <ArrowUpRight />
            </button>
          </div>
          {bagNotice && <p className="form-success detail-notice">{bagNotice}</p>}
          <button className="wishlist-detail" onClick={() => void toggleWishlist(product.slug)}>
            <Heart
              fill={
                wishlist.includes(product.id) || wishlist.includes(product.slug)
                  ? "currentColor"
                  : "none"
              }
            />
            {wishlist.includes(product.id) || wishlist.includes(product.slug)
              ? "Saved to wishlist"
              : "Add to wishlist"}
          </button>
          <div className="detail-notes">
            <p>Includes 0.8m matching unstitched silk blouse piece (unless pre-draped)</p>
            <p>Complimentary insured courier delivery above ₹10,000</p>
            <p>Silk Mark certified · Dry clean only · Muslin storage bag included</p>
          </div>
        </div>
      </div>

      <section className="reviews-section">
        <div className="reviews-header">
          <div>
            <p className="eyebrow">CLIENT NOTES</p>
            <h2>
              Reviews{" "}
              {reviewsQuery.data && reviewsQuery.data.total_reviews > 0
                ? `(${reviewsQuery.data.average_rating} ★ · ${reviewsQuery.data.total_reviews})`
                : ""}
            </h2>
          </div>
        </div>

        <div className="reviews-grid">
          <div className="reviews-list">
            {reviewsQuery.data?.reviews.length ? (
              reviewsQuery.data.reviews.map((rev) => (
                <article className="review-card" key={rev.id}>
                  <div className="review-stars">
                    {Array.from({ length: rev.rating }).map((_, idx) => (
                      <Star key={idx} size={13} fill="currentColor" />
                    ))}
                    {rev.is_verified_purchase && <span>Verified buyer</span>}
                  </div>
                  {rev.title && <h3>{rev.title}</h3>}
                  <p>{rev.body}</p>
                  <small>
                    {rev.author_name} · {new Date(rev.created_at).toLocaleDateString("en-IN")}
                  </small>
                </article>
              ))
            ) : (
              <p className="reviews-empty">
                No client notes yet for this weave. Be the first to share how it drapes.
              </p>
            )}
          </div>

          <div className="review-form-card">
            <p className="eyebrow">WRITE A REVIEW</p>
            {user ? (
              <form className="auth-form" onSubmit={handleReviewSubmit}>
                <label>
                  Rating
                  <select value={rating} onChange={(e) => setRating(Number(e.target.value))}>
                    <option value={5}>5 — Heirloom quality</option>
                    <option value={4}>4 — Refined drape</option>
                    <option value={3}>3 — Satisfactory</option>
                    <option value={2}>2 — Needs improvement</option>
                    <option value={1}>1 — Disappointing</option>
                  </select>
                </label>
                <label>
                  Headline (optional)
                  <input
                    value={reviewTitle}
                    onChange={(e) => setReviewTitle(e.target.value)}
                    placeholder="Lustrous zari & effortless fall"
                  />
                </label>
                <label>
                  Your experience
                  <textarea
                    rows={3}
                    required
                    minLength={5}
                    value={reviewBody}
                    onChange={(e) => setReviewBody(e.target.value)}
                    placeholder="Share thoughts on the silk weight, zari work and drape..."
                  />
                </label>
                {reviewStatus && <p className="form-success">{reviewStatus}</p>}
                <button className="button dark" disabled={submittingReview}>
                  {submittingReview ? "Publishing…" : "Submit review"}
                </button>
              </form>
            ) : (
              <p className="reviews-empty">
                <Link to="/login" style={{ textDecoration: "underline" }}>
                  Sign in
                </Link>{" "}
                to share a review for this saree.
              </p>
            )}
          </div>
        </div>
      </section>
      <AuthModal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onAuthenticated={() => {
          setAuthModalOpen(false);
          navigate("/checkout");
        }}
        headline={`Complete purchase of ${product.name}`}
      />
    </>
  );
}
