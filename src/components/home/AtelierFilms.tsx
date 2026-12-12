import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router";
import { formatPrice } from "../../data/catalog";
import { AutoVideo } from "../AutoVideo";

const ATELIER_FILMS = [
  {
    id: "film-bridal",
    title: "Crimson Coin-Buti Banarasi",
    subtitle: "Bridal Shoot · 720p Motion",
    src: "/videos/real-bridal-saree-shoot.mp4#t=1",
    poster: "/images/real-crimson-brocade-bridal.jpg",
    price: 34200,
    slug: "paithani-saffron-magenta",
  },
  {
    id: "film-reel-1",
    title: "Liquid Gold Tissue Organza",
    subtitle: "Atelier Walk · Golden Hour",
    src: "/videos/real-saree-reel-1.mp4",
    poster: "/images/real-liquid-gold-tissue.jpg",
    price: 26900,
    slug: "antique-bronze-atelier-silk",
  },
  {
    id: "film-reel-2",
    title: "Moss Olive Heritage Zari",
    subtitle: "Zari & Border Close-Up",
    src: "/videos/real-saree-reel-2.mp4",
    poster: "/images/real-olive-zari.jpg",
    price: 24800,
    slug: "olive-zari-kanjeevaram",
  },
  {
    id: "film-half-saree",
    title: "Pattu Pavadai Half Saree",
    subtitle: "Langa Voni Motion Study",
    src: "/videos/half-saree.mp4",
    poster: "/images/half-saree-1.jpg",
    price: 18900,
    slug: "mango-emerald-half-saree",
  },
];

export function AtelierFilms() {
  return (
    <section className="atelier-films">
      <div className="section-heading">
        <div>
          <p className="eyebrow">ATELIER MOTION / 04 FILMS</p>
          <h2>Sarees in motion</h2>
        </div>
        <Link to="/shop">
          Explore all sarees <ArrowUpRight />
        </Link>
      </div>
      <div className="films-grid">
        {ATELIER_FILMS.map((film, idx) => (
          <article className="film-card" key={film.id}>
            <div className="film-frame">
              <span className="film-index">{String(idx + 1).padStart(2, "0")}</span>
              <AutoVideo src={film.src} poster={film.poster} />
            </div>
            <div className="film-meta">
              <div>
                <p className="eyebrow">{film.subtitle}</p>
                <h3>{film.title}</h3>
                <strong>{formatPrice(film.price)}</strong>
              </div>
              <Link to={`/product/${film.slug}`} aria-label={`Shop ${film.title}`}>
                <ArrowUpRight size={16} />
              </Link>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
