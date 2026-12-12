import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight, ChevronRight, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { fetchProducts } from "../api/commerce";
import { ProductCard } from "../components/ProductCard";
import { AutoVideo } from "../components/AutoVideo";
import { handleImageError } from "../components/mediaFallback";
import { AtelierFilms } from "../components/home/AtelierFilms";
import { FabricFinish } from "../components/home/FabricFinish";
import { Lookbook } from "../components/home/Lookbook";
import { OffersSlider } from "../components/home/OffersSlider";
import { StyleReel } from "../components/home/StyleReel";
import { collections, formatPrice, occasions, products as fallbackProducts } from "../data/catalog";
import { useShop } from "../state/shopContext";

export function Home() {
  const [active, setActive] = useState(0);
  const [collection, setCollection] = useState(0);
  const [occasion, setOccasion] = useState(0);
  const [look, setLook] = useState<string[]>([]);
  const reduceMotion = useReducedMotion();
  const navigate = useNavigate();
  const { addToCart } = useShop();

  const productsQuery = useQuery({
    queryKey: ["products", "home"],
    queryFn: () => fetchProducts({}),
    retry: false,
  });
  const catalogList = productsQuery.data?.length ? productsQuery.data : fallbackProducts;

  const bySlug = new Map(catalogList.map((item) => [item.slug, item]));
  const pickSlugs = (slugs: string[], exclude: Set<string>) => {
    const picked: (typeof catalogList)[number][] = [];
    for (const s of slugs) {
      const item = bySlug.get(s);
      if (item && !exclude.has(item.slug)) picked.push(item);
    }
    if (picked.length < 4) {
      for (const item of catalogList) {
        if (!exclude.has(item.slug) && !picked.some((p) => p.slug === item.slug)) {
          picked.push(item);
          if (picked.length === 4) break;
        }
      }
    }
    picked.forEach((p) => exclude.add(p.slug));
    return picked;
  };

  const used = new Set<string>();
  const heroProducts = pickSlugs(
    [
      "kanjeevaram-crimson-bridal",
      "vermilion-pearl-kanjeevaram",
      "mustard-plum-korvai-kanjeevaram",
      "rose-coral-tissue-organza",
    ],
    used,
  );
  const justArrived = pickSlugs(
    [
      "taupe-checks-kora-cotton",
      "haldi-ikat-patola-silk",
      "plum-checked-silver-kanjeevaram",
      "kasavu-copper-handloom",
    ],
    used,
  );
  const trousseauOptions = pickSlugs(
    [
      "kasavu-crimson-half-saree",
      "crimson-polka-black-border-silk",
      "paisley-slate-mul-cotton",
      "honey-ochre-linen-silk",
    ],
    used,
  );
  const product = heroProducts[active % heroProducts.length];

  const rotate = (direction: number) =>
    setActive((active + direction + heroProducts.length) % heroProducts.length);
  const lookProducts = trousseauOptions.filter((item) => look.includes(item.id));
  const lookTotal = lookProducts.reduce((sum, item) => sum + item.price, 0);

  useEffect(() => {
    if (reduceMotion) return;
    const timer = window.setInterval(
      () => setOccasion((value) => (value + 1) % occasions.length),
      3600,
    );
    return () => window.clearInterval(timer);
  }, [reduceMotion]);

  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">THE HANDLOOM COLLECTION · 2026</p>
          <AnimatePresence mode="wait">
            <motion.div
              key={product.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
            >
              <h1>{product.name}</h1>
              <p className="hero-description">{product.description}</p>
              <div className="hero-price">
                <strong>{formatPrice(product.price)}</strong>
                <s>{formatPrice(product.originalPrice)}</s>
                <span>{Math.round((1 - product.price / product.originalPrice) * 100)}% less</span>
              </div>
              <div className="hero-options">
                <span>Weave — {product.weave}</span>
                <span>Shade — {product.colours.join(" / ")}</span>
              </div>
              <div className="hero-buttons">
                <button className="button dark" onClick={() => void addToCart(product)}>
                  Shop this saree <ArrowUpRight />
                </button>
                <Link className="button text-button" to={`/product/${product.slug}`}>
                  View details
                </Link>
              </div>
            </motion.div>
          </AnimatePresence>
          <div className="hero-controls">
            <button onClick={() => rotate(-1)} aria-label="Previous saree">
              <ArrowLeft />
            </button>
            <span>
              {String(active + 1).padStart(2, "0")} <i />{" "}
              {String(heroProducts.length).padStart(2, "0")}
            </span>
            <button onClick={() => rotate(1)} aria-label="Next saree">
              <ArrowRight />
            </button>
          </div>
        </div>
        <div className="hero-stage">
          <div className="stage-label">MASTER WEAVES</div>
          <AnimatePresence mode="wait">
            <motion.img
              key={product.id}
              src={product.image}
              alt={product.alt}
              onError={handleImageError}
              initial={{ opacity: 0, scale: 1.05 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: reduceMotion ? 0 : 0.65 }}
              drag="x"
              dragConstraints={{ left: 0, right: 0 }}
              onDragEnd={(_, info) =>
                Math.abs(info.offset.x) > 60 && rotate(info.offset.x > 0 ? -1 : 1)
              }
            />
          </AnimatePresence>
          <p className="vertical-copy">KANCHIPURAM · VARANASI · NEW DELHI</p>
          <button
            className="scroll-cue"
            onClick={() => document.querySelector("#new")?.scrollIntoView({ behavior: "smooth" })}
          >
            <ArrowDown />
            Scroll to discover
          </button>
        </div>
      </section>

      <section className="editorial-intro" id="new">
        <p className="eyebrow">ATELIER / NOTE 01</p>
        <h2>
          Six yards of grace.
          <br />
          <em>Nothing</em> without soul.
        </h2>
        <p>
          Heirloom Kanjeevarams, kadwa Banarasi brocades, sheer Chanderi tissues and hand-block mul
          cottons—woven by master artisans for modern celebrations.
        </p>
      </section>

      <section className="product-section">
        <div className="section-heading">
          <div>
            <p className="eyebrow">THE NEW EDIT</p>
            <h2>Just arrived</h2>
          </div>
          <Link to="/shop">
            View all {catalogList.length} sarees <ArrowUpRight />
          </Link>
        </div>
        <div className="product-grid">
          {justArrived.map((item) => (
            <ProductCard product={item} key={item.id} />
          ))}
        </div>
      </section>

      <section className="collections" id="collections">
        <div className="section-heading light">
          <div>
            <p className="eyebrow">04 CURATED WORLDS</p>
            <h2>Discover your weave</h2>
          </div>
          <p>Explore regional craft</p>
        </div>
        <div className="collection-strips">
          {collections.map((item, index) => (
            <motion.button
              key={item.name}
              className={collection === index ? "collection-strip active" : "collection-strip"}
              onHoverStart={() => setCollection(index)}
              onClick={() => {
                if (collection === index) {
                  navigate(`/shop?category=${item.slug}`);
                } else {
                  setCollection(index);
                }
              }}
              layout
            >
              <img src={item.image} alt={item.name} onError={handleImageError} />
              <div className="collection-overlay">
                <span>0{index + 1}</span>
                <div>
                  <p>{item.kicker}</p>
                  <h3>{item.name}</h3>
                  <small>{item.count} sarees</small>
                </div>
                <ChevronRight />
              </div>
            </motion.button>
          ))}
        </div>
      </section>

      <section className="look-builder">
        <div className="look-visual">
          <p className="eyebrow">CURATE YOUR TROUSSEAU</p>
          <h2>
            Build your
            <br />
            <em>own trunk.</em>
          </h2>
          <div className="look-collage">
            <img
              src="/images/real-amber-zardozi-portrait.jpg"
              alt="Curated trousseau bridal silk close-up with hand-embroidered zardozi blouse"
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
              onError={handleImageError}
            />
            <span>{look.length || "0"} / 4 SELECTED</span>
          </div>
        </div>
        <div className="look-panel">
          <div>
            <p className="eyebrow">YOUR TROUSSEAU EDIT</p>
            <h3>Choose the sarees</h3>
            <p>
              Combine ceremonial and daytime drapes into a cohesive wardrobe. Custom pre-draping
              available on each saree page.
            </p>
          </div>
          <div className="look-list">
            {trousseauOptions.map((item, index) => {
              const selected = look.includes(item.id);
              return (
                <button
                  key={item.id}
                  onClick={() =>
                    setLook((current) =>
                      selected ? current.filter((id) => id !== item.id) : [...current, item.id],
                    )
                  }
                >
                  <span>0{index + 1}</span>
                  <img src={item.image} alt={item.alt} onError={handleImageError} />
                  <div>
                    <strong>{item.name}</strong>
                    <small>{item.weave}</small>
                  </div>
                  <b>{selected ? "−" : <Plus />}</b>
                </button>
              );
            })}
          </div>
          <div className="look-ticket">
            <span>{look.length} sarees</span>
            <strong>{formatPrice(lookTotal)}</strong>
            <button
              disabled={!look.length}
              onClick={() => lookProducts.forEach((item) => void addToCart(item))}
            >
              Add trousseau edit <ArrowUpRight />
            </button>
          </div>
        </div>
      </section>

      <section className="studio">
        <AutoVideo
          src="/videos/real-bridal-saree-shoot.mp4#t=1"
          poster="/images/real-bridal-crimson.jpg"
          alt="VAEL Bridal Atelier silk campaign film"
        />
        <div className="studio-overlay">
          <p className="eyebrow">VAEL BRIDAL ATELIER / 02</p>
          <h2>
            Woven for vows.
            <br />
            <em>Kept for generations.</em>
          </h2>
          <Link className="button ivory" to="/shop?category=bridal-kanjeevaram">
            Explore bridal silks <ArrowUpRight />
          </Link>
        </div>
        <span className="studio-caption">Pure gold zari and hand-spun mulberry silk.</span>
      </section>

      <AtelierFilms />
      <StyleReel />
      <OffersSlider />
      <Lookbook />
      <FabricFinish />

      <section className="occasions">
        <p className="eyebrow">DRAPE FOR THE MOMENT</p>
        <h2>
          Every ceremony deserves
          <br />a distinct weave.
        </h2>
        <div className="occasion-grid">
          {occasions.map((item, index) => (
            <button
              key={item.name}
              className={occasion === index ? "occasion-tile active" : "occasion-tile"}
              onClick={() => setOccasion(index)}
            >
              <small>{String(index + 1).padStart(2, "0")}</small>
              <span>{item.name}</span>
              <ArrowUpRight />
            </button>
          ))}
        </div>
        <div className="occasion-detail">
          <span>
            0{occasion + 1} / 0{occasions.length}
          </span>
          <div>
            <p>THE {occasions[occasion].name.toUpperCase()} EDIT</p>
            <h3>{occasions[occasion].name}</h3>
            <p>{occasions[occasion].note}</p>
          </div>
          <Link to={`/shop?category=${occasions[occasion].category}`}>
            Discover the edit <ArrowUpRight />
          </Link>
        </div>
      </section>
    </>
  );
}
