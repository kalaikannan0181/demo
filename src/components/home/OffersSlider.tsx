import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, ArrowUpRight, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router";
import { fetchProducts } from "../../api/commerce";
import { offers } from "../../data/campaigns";
import { formatPrice, products as fallbackProducts } from "../../data/catalog";
import { AutoVideo } from "../AutoVideo";
import { handleImageError } from "../mediaFallback";

export function OffersSlider() {
  const [active, setActive] = useState(0);
  const [paused, setPaused] = useState(false);

  const productsQuery = useQuery({
    queryKey: ["products", "home"],
    queryFn: () => fetchProducts({}),
    retry: false,
  });
  const catalogList = productsQuery.data?.length ? productsQuery.data : fallbackProducts;

  useEffect(() => {
    if (paused) return;
    const timer = window.setInterval(() => setActive((value) => (value + 1) % offers.length), 6500);
    return () => window.clearInterval(timer);
  }, [paused]);

  const offer = offers[active];
  const linkedProduct =
    catalogList.find((item) => item.slug === offer.productId || item.id === offer.productId) ??
    fallbackProducts.find((item) => item.slug === offer.productId || item.id === offer.productId) ??
    catalogList[0];

  const move = (step: number) => setActive((active + step + offers.length) % offers.length);

  return (
    <section
      className="offers-section"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
    >
      <div className="offers-title">
        <p className="eyebrow">PRIVATE OFFERS</p>
        <h2>Made for the moment.</h2>
      </div>
      <div className="offer-card">
        <div className="offer-media">
          {"video" in offer && offer.video ? (
            <AutoVideo
              key={offer.id}
              src={offer.video}
              poster={offer.image}
              alt={offer.title}
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          ) : (
            <img key={offer.id} src={offer.image} alt={offer.title} onError={handleImageError} />
          )}
          {linkedProduct ? (
            <div className="offer-media-caption">
              <span>FEATURED DRAPE</span>
              <strong>{linkedProduct.name}</strong>
              <small>{linkedProduct.weave}</small>
            </div>
          ) : null}
        </div>

        <div className="offer-copy">
          <div className="offer-top-meta">
            <span>
              0{active + 1} / 0{offers.length}
            </span>
            <span className="offer-edit-pill">
              <Sparkles size={12} /> {offer.editLabel}
            </span>
          </div>

          <p className="eyebrow">{offer.detail}</p>
          <h3>{offer.title}</h3>
          <p className="offer-desc">{offer.description}</p>

          {linkedProduct ? (
            <div className="offer-details-grid">
              <div className="offer-detail-cell">
                <span>Featured Saree</span>
                <strong>{linkedProduct.name}</strong>
              </div>
              <div className="offer-detail-cell">
                <span>Atelier Price</span>
                <strong>
                  {formatPrice(linkedProduct.price)}{" "}
                  <s>{formatPrice(linkedProduct.originalPrice)}</s>
                </strong>
              </div>
              <div className="offer-detail-cell">
                <span>Weave &amp; Origin</span>
                <strong>{linkedProduct.weave}</strong>
              </div>
              <div className="offer-detail-cell">
                <span>Colour &amp; Length</span>
                <strong>{linkedProduct.colours.join(" · ")} · 5.5m + Blouse</strong>
              </div>
            </div>
          ) : null}

          <div className="offer-highlights">
            {offer.highlights.map((tag) => (
              <span key={tag}>{tag}</span>
            ))}
          </div>

          <small>{offer.validity}</small>

          <div className="offer-cta-row">
            <Link className="button dark" to={`/product/${offer.productId}`}>
              Shop the offer <ArrowUpRight />
            </Link>
            <Link className="button ghost" to="/shop">
              Browse collection
            </Link>
          </div>
        </div>

        <div className="offer-controls">
          <button onClick={() => move(-1)} aria-label="Previous offer">
            <ArrowLeft />
          </button>
          <button onClick={() => move(1)} aria-label="Next offer">
            <ArrowRight />
          </button>
        </div>

        <div className="offer-dots">
          {offers.map((item, index) => (
            <button
              className={index === active ? "active" : ""}
              onClick={() => setActive(index)}
              aria-label={`View ${item.title}`}
              key={item.id}
            />
          ))}
        </div>
      </div>
    </section>
  );
}
