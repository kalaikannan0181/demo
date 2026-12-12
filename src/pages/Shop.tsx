import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import { fetchCategories, fetchProducts } from "../api/commerce";
import { ProductCard } from "../components/ProductCard";
import { products as fallbackProducts } from "../data/catalog";

const FALLBACK_CATEGORIES = [
  { slug: "bridal-kanjeevaram", name: "Bridal Kanjeevaram" },
  { slug: "banarasi-atelier", name: "Banarasi Atelier" },
  { slug: "daylight-drapes", name: "Daylight Drapes" },
  { slug: "cocktail-organza", name: "Cocktail Organza" },
  { slug: "heritage-ikat", name: "Heritage Ikat" },
  { slug: "half-sarees", name: "Half Sarees & Pattu Pavadai" },
];

export function Shop() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeCategory = searchParams.get("category") || "";
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("newest");

  const categoriesQuery = useQuery({
    queryKey: ["categories"],
    queryFn: fetchCategories,
    retry: false,
  });

  const productsQuery = useQuery({
    queryKey: ["products", activeCategory, sort],
    queryFn: () => fetchProducts({ category: activeCategory || undefined, sort }),
    retry: false,
  });

  const categories = categoriesQuery.data?.length ? categoriesQuery.data : FALLBACK_CATEGORIES;

  const filtered = useMemo(() => {
    const source = productsQuery.data?.length ? productsQuery.data : fallbackProducts;
    let list = source.filter((item) => {
      const matchesCat =
        !activeCategory ||
        item.categorySlug === activeCategory ||
        item.category.toLowerCase().includes(activeCategory.toLowerCase());
      const matchesQuery =
        !query.trim() ||
        `${item.name} ${item.category} ${item.weave} ${item.colours.join(" ")}`
          .toLowerCase()
          .includes(query.toLowerCase());
      return matchesCat && matchesQuery;
    });
    if (!productsQuery.data) {
      if (sort === "price_asc") list = [...list].sort((a, b) => a.price - b.price);
      if (sort === "price_desc") list = [...list].sort((a, b) => b.price - a.price);
      if (sort === "name_asc") list = [...list].sort((a, b) => a.name.localeCompare(b.name));
    }
    if (sort === "newest") {
      const heroIdx = list.findIndex((item) => item.slug === "kanjeevaram-crimson-bridal");
      if (heroIdx > 0) {
        const ordered = [...list];
        const [first] = ordered.splice(heroIdx, 1);
        ordered.unshift(first);
        return ordered;
      }
    }
    return list;
  }, [productsQuery.data, activeCategory, query, sort]);

  const setCategory = (slug: string) => {
    const next = new URLSearchParams(searchParams);
    if (slug) next.set("category", slug);
    else next.delete("category");
    setSearchParams(next);
  };

  return (
    <div className="shop-page">
      <div className="shop-heading">
        <p className="eyebrow">THE HANDLOOM ARCHIVE</p>
        <h1>Shop sarees</h1>
        <p>Heirloom Kanjeevarams, Varanasi brocades, Chanderi tissues and contemporary organzas.</p>
      </div>
      <div className="shop-chips" role="tablist" aria-label="Filter by saree weave">
        <button className={!activeCategory ? "active" : ""} onClick={() => setCategory("")}>
          All weaves
        </button>
        {categories.map((cat) => (
          <button
            key={cat.slug}
            className={activeCategory === cat.slug ? "active" : ""}
            onClick={() => setCategory(cat.slug)}
          >
            {cat.name}
          </button>
        ))}
      </div>
      <div className="shop-toolbar">
        <label>
          <Search />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search by weave, shade or silk"
          />
        </label>
        <span>{productsQuery.isLoading ? "Loading catalogue…" : `${filtered.length} sarees`}</span>
        <select
          aria-label="Sort sarees"
          value={sort}
          onChange={(event) => setSort(event.target.value)}
        >
          <option value="newest">Newest weaves</option>
          <option value="price_asc">Price: low to high</option>
          <option value="price_desc">Price: high to low</option>
          <option value="name_asc">Name: A to Z</option>
        </select>
      </div>
      {productsQuery.isError && (
        <div
          className="form-error"
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: "18px",
          }}
        >
          <span>Live server catalogue unavailable — showing cached archive entries.</span>
          <button type="button" className="form-link" onClick={() => void productsQuery.refetch()}>
            Retry connection
          </button>
        </div>
      )}
      <div className="product-grid">
        {filtered.map((item) => (
          <ProductCard product={item} key={item.id} />
        ))}
      </div>
    </div>
  );
}
