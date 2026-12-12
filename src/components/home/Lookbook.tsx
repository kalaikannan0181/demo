import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, ArrowRight, ArrowUpRight } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { formatPrice, products } from "../../data/catalog";
import { lookbookChapters } from "../../data/campaigns";
import { handleImageError } from "../mediaFallback";

export function Lookbook() {
  const [chapter, setChapter] = useState(0);
  const page = lookbookChapters[chapter];
  const product = products.find((item) => item.slug === page.productSlug) || products[0];
  const move = (step: number) =>
    setChapter((chapter + step + lookbookChapters.length) % lookbookChapters.length);
  return (
    <section className="lookbook">
      <div className="lookbook-title">
        <p className="eyebrow">VOLUME 01 / THE SAREE ARCHIVE</p>
        <h2>
          The Lookbook —<br />
          <em>discover every weave.</em>
        </h2>
      </div>
      <div className="book">
        <AnimatePresence mode="wait">
          <motion.div
            className="book-spread"
            key={page.title}
            initial={{ opacity: 0, rotateY: -8 }}
            animate={{ opacity: 1, rotateY: 0 }}
            exit={{ opacity: 0, rotateY: 8 }}
          >
            <div className="book-photo">
              {"video" in page && page.video ? (
                <video
                  src={page.video}
                  autoPlay
                  loop
                  muted
                  playsInline
                  style={{ width: "100%", height: "100%", objectFit: "cover" }}
                />
              ) : (
                <img src={page.image} alt={page.title} onError={handleImageError} />
              )}
              <span>{String(chapter + 1).padStart(2, "0")}</span>
              <h3>{page.title}</h3>
            </div>
            <div className="book-page">
              <p className="eyebrow">{page.title}</p>
              <h3>{page.note}</h3>
              <img src={product.image} alt={product.alt} onError={handleImageError} />
              <div>
                <div>
                  <strong>{product.name}</strong>
                  <span>{formatPrice(product.price)}</span>
                </div>
                <p>
                  {product.weave}
                  <br />
                  {product.colours.join(" / ")}
                </p>
              </div>
              <Link to={`/product/${product.slug}`}>
                Shop this saree <ArrowUpRight />
              </Link>
            </div>
          </motion.div>
        </AnimatePresence>
        <button className="book-prev" onClick={() => move(-1)} aria-label="Previous chapter">
          <ArrowLeft />
        </button>
        <button className="book-next" onClick={() => move(1)} aria-label="Next chapter">
          <ArrowRight />
        </button>
      </div>
      <div className="chapter-chips">
        {lookbookChapters.map((item, index) => (
          <button
            className={chapter === index ? "active" : ""}
            onClick={() => setChapter(index)}
            key={item.title}
          >
            {String(index + 1).padStart(2, "0")} {item.title}
          </button>
        ))}
      </div>
    </section>
  );
}
