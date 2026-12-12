import { useQuery } from "@tanstack/react-query";
import { motion, useReducedMotion, useScroll, useTransform } from "framer-motion";
import { ArrowUpRight } from "lucide-react";
import { useRef } from "react";
import { Link } from "react-router";
import { fetchProducts } from "../../api/commerce";
import { formatPrice, products as fallbackProducts } from "../../data/catalog";
import { AutoVideo } from "../AutoVideo";
import { handleImageError } from "../mediaFallback";

export function StyleReel() {
  const section = useRef<HTMLElement>(null);
  const reduceMotion = useReducedMotion();
  const { scrollYProgress } = useScroll({ target: section, offset: ["start start", "end end"] });
  const x = useTransform(scrollYProgress, [0, 1], ["0%", "-52%"]);
  const productsQuery = useQuery({
    queryKey: ["products", "home"],
    queryFn: () => fetchProducts({}),
    retry: false,
  });
  const excludedSlugs = new Set([
    "kanjeevaram-crimson-bridal",
    "paithani-saffron-magenta",
    "antique-bronze-atelier-silk",
    "olive-zari-kanjeevaram",
    "mango-emerald-half-saree",
  ]);
  const pool = (productsQuery.data?.length ? productsQuery.data : fallbackProducts).filter(
    (item) => !excludedSlugs.has(item.slug),
  );
  const keralaItem = pool.find((item) => item.slug === "kasavu-copper-handloom");
  const cards = [
    ...(keralaItem ? [keralaItem] : []),
    ...pool.filter((item) => item.slug !== "kasavu-copper-handloom"),
  ].slice(0, 8);

  return (
    <section className="style-reel" ref={section}>
      <div className="style-reel-sticky">
        <div className="reel-heading">
          <p className="eyebrow">THE WEAVE REEL / 01—08</p>
          <h2>
            Six yards. Pure silk.
            <br />
            <em>Effortlessly timeless.</em>
          </h2>
        </div>
        <motion.div className="reel-track" style={{ x: reduceMotion ? 0 : x }}>
          {cards.map((product, index) => (
            <article className="reel-card" key={product.id}>
              <span>{String(index + 1).padStart(2, "0")}</span>
              {product.video ? (
                <AutoVideo src={product.video} poster={product.image} alt={product.alt} />
              ) : (
                <img src={product.image} alt={product.alt} onError={handleImageError} />
              )}
              <div>
                <p>{product.weave}</p>
                <h3>{product.name}</h3>
                <strong>{formatPrice(product.price)}</strong>
                <Link to={`/product/${product.slug}`} aria-label={`Shop ${product.name}`}>
                  <ArrowUpRight />
                </Link>
              </div>
            </article>
          ))}
        </motion.div>
        <div className="reel-ribbon">
          <span>KANJEEVARAM · BANARASI · PAITHANI · HALF SAREE · PATOLA · ORGANZA · </span>
          <span aria-hidden="true">
            KANJEEVARAM · BANARASI · PAITHANI · HALF SAREE · PATOLA · ORGANZA ·{" "}
          </span>
        </div>
      </div>
    </section>
  );
}
