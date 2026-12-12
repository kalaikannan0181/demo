import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowUp,
  Copy,
  ExternalLink,
  Film,
  Image as ImageIcon,
  Pencil,
  Plus,
  Star,
  Trash2,
  Upload,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import {
  addAdminProductMedia,
  addAdminVariant,
  archiveAdminProduct,
  bulkAdjustPrices,
  createAdminProduct,
  deleteAdminMedia,
  deleteAdminVariant,
  duplicateAdminProduct,
  fetchAdminProducts,
  fetchAllProductImages,
  fetchCategories,
  fetchCollections,
  fetchPriceHistory,
  reorderProductImages,
  setPrimaryProductImage,
  updateAdminMedia,
  updateAdminProduct,
  updateAdminVariant,
  updateProductPrice,
  uploadAdminProductMedia,
} from "../../api/admin";
import { formatPrice } from "../../data/catalog";

export function AdminProductsListPage() {
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const [query, setQuery] = useState(searchParams.get("q") || "");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [stockFilter, setStockFilter] = useState("all");
  const [notice, setNotice] = useState("");

  const productsQuery = useQuery({ queryKey: ["admin-products"], queryFn: fetchAdminProducts });
  const categoriesQuery = useQuery({ queryKey: ["categories"], queryFn: fetchCategories });

  const filtered = useMemo(() => {
    const items = productsQuery.data || [];
    const q = query.trim().toLowerCase();
    return items.filter((p) => {
      const totalStock = (p.variants || []).reduce((acc, v) => acc + v.availableQuantity, 0);
      if (categoryFilter !== "all" && p.categorySlug !== categoryFilter) return false;
      if (stockFilter === "low" && totalStock > 5) return false;
      if (stockFilter === "out" && totalStock > 0) return false;
      if (!q) return true;
      return (
        p.name.toLowerCase().includes(q) ||
        p.slug.toLowerCase().includes(q) ||
        (p.variants || []).some((v) => v.sku.toLowerCase().includes(q))
      );
    });
  }, [productsQuery.data, query, categoryFilter, stockFilter]);

  const refreshAll = () => {
    queryClient.invalidateQueries({ queryKey: ["admin-products"] });
    queryClient.invalidateQueries({ queryKey: ["products"] });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D8D2C4] pb-4">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#8C6B38]">
            Catalogue Control
          </p>
          <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Products</h1>
        </div>
        <Link
          to="/admin/products/new"
          className="px-4 py-2.5 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-wider flex items-center gap-2"
        >
          <Plus className="w-4 h-4" /> New Saree
        </Link>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-900 text-xs">
          {notice}
        </div>
      )}

      <div className="bg-white border border-[#D8D2C4] p-4 flex flex-wrap gap-3">
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search name, slug, or SKU..."
          className="flex-1 min-w-[220px] px-3 py-2 bg-[#FAF8F4] border border-[#D8D2C4] text-sm"
        />
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="px-3 py-2 bg-[#FAF8F4] border border-[#D8D2C4] text-sm"
        >
          <option value="all">All Categories</option>
          {(categoriesQuery.data || []).map((c) => (
            <option key={c.id} value={c.slug}>
              {c.name}
            </option>
          ))}
        </select>
        <select
          value={stockFilter}
          onChange={(e) => setStockFilter(e.target.value)}
          className="px-3 py-2 bg-[#FAF8F4] border border-[#D8D2C4] text-sm"
        >
          <option value="all">All Stock Levels</option>
          <option value="low">Low Stock (&le; 5)</option>
          <option value="out">Out of Stock</option>
        </select>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-left border-collapse text-sm">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-[11px] uppercase tracking-wider text-[#1E2A32]/75">
              <th className="p-3">Product</th>
              <th className="p-3">SKU(s)</th>
              <th className="p-3">Category</th>
              <th className="p-3">Selling</th>
              <th className="p-3">Original</th>
              <th className="p-3">Sizes / Colours</th>
              <th className="p-3">Stock</th>
              <th className="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {filtered.map((p) => {
              const totalStock = (p.variants || []).reduce(
                (acc, v) => acc + v.availableQuantity,
                0,
              );
              const discountPct =
                p.originalPrice > p.price
                  ? Math.round(((p.originalPrice - p.price) / p.originalPrice) * 100)
                  : 0;
              return (
                <tr key={p.slug} className="hover:bg-[#FAF8F4]/70">
                  <td className="p-3">
                    <div className="flex items-center gap-3">
                      <img
                        src={p.image}
                        alt={p.name}
                        className="w-12 h-14 object-cover border border-[#D8D2C4] shrink-0"
                      />
                      <div>
                        <p className="font-medium text-[#1E2A32]">{p.name}</p>
                        <p className="text-xs text-[#1E2A32]/60">{p.slug}</p>
                      </div>
                    </div>
                  </td>
                  <td className="p-3 text-xs font-mono">
                    {(p.variants || [])
                      .map((v) => v.sku)
                      .slice(0, 2)
                      .join(", ") || "—"}
                  </td>
                  <td className="p-3 text-xs">{p.category}</td>
                  <td className="p-3 font-semibold text-[#8C6B38]">
                    {formatPrice(p.price)}
                    {discountPct > 0 && (
                      <span className="ml-1.5 text-[10px] text-emerald-700">(-{discountPct}%)</span>
                    )}
                  </td>
                  <td className="p-3 text-xs text-[#1E2A32]/60 line-through">
                    {formatPrice(p.originalPrice)}
                  </td>
                  <td className="p-3 text-xs">
                    {p.sizes.length} sizes · {p.colours.length} colours
                  </td>
                  <td className="p-3">
                    <span
                      className={`px-2 py-0.5 text-xs font-medium border ${
                        totalStock === 0
                          ? "bg-red-50 border-red-200 text-red-700"
                          : totalStock <= 5
                            ? "bg-amber-50 border-amber-200 text-amber-800"
                            : "bg-emerald-50 border-emerald-200 text-emerald-800"
                      }`}
                    >
                      {totalStock}
                    </span>
                  </td>
                  <td className="p-3 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <Link
                        to={`/product/${p.slug}`}
                        target="_blank"
                        className="p-1.5 border border-[#D8D2C4] hover:border-[#8C6B38]"
                        title="Preview on Storefront"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                      </Link>
                      {p.backendId && (
                        <>
                          <Link
                            to={`/admin/products/${p.backendId}/edit`}
                            className="p-1.5 border border-[#D8D2C4] hover:border-[#8C6B38]"
                            title="Edit Product & Variants"
                          >
                            <Pencil className="w-3.5 h-3.5" />
                          </Link>
                          <button
                            type="button"
                            onClick={async () => {
                              await duplicateAdminProduct(p.backendId!);
                              setNotice(`Duplicated "${p.name}" as draft.`);
                              refreshAll();
                            }}
                            className="p-1.5 border border-[#D8D2C4] hover:border-[#8C6B38]"
                            title="Duplicate Product"
                          >
                            <Copy className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={async () => {
                              await archiveAdminProduct(p.backendId!);
                              setNotice(`Archived "${p.name}".`);
                              refreshAll();
                            }}
                            className="p-1.5 border border-[#D8D2C4] text-red-700 hover:border-red-400"
                            title="Archive Product"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminProductFormPage() {
  const { id } = useParams<{ id?: string }>();
  const isEdit = Boolean(id);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const productsQuery = useQuery({ queryKey: ["admin-products"], queryFn: fetchAdminProducts });
  const categoriesQuery = useQuery({ queryKey: ["categories"], queryFn: fetchCategories });
  const collectionsQuery = useQuery({ queryKey: ["collections"], queryFn: fetchCollections });

  const existing = useMemo(
    () => (isEdit ? (productsQuery.data || []).find((p) => p.backendId === id) : undefined),
    [isEdit, productsQuery.data, id],
  );

  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [categorySlug, setCategorySlug] = useState("bridal-kanjeevaram");
  const [collectionSlug, setCollectionSlug] = useState("");
  const [description, setDescription] = useState("");
  const [originalPrice, setOriginalPrice] = useState("24900");
  const [sellingPrice, setSellingPrice] = useState("19900");
  const [imageUrl, setImageUrl] = useState("/images/real-bridal-crimson.jpg");
  const [imageAlt, setImageAlt] = useState("Handwoven VAEL saree");
  const [videoUrl, setVideoUrl] = useState("");
  const [status, setStatus] = useState<"active" | "draft" | "archived">("active");
  const [isFeatured, setIsFeatured] = useState(true);
  const [isNewArrival, setIsNewArrival] = useState(true);
  const [isBestSeller, setIsBestSeller] = useState(false);

  // Initial variant on create
  const [sku, setSku] = useState("VAEL-NEW-01");
  const [size, setSize] = useState("5.5m + Blouse");
  const [colour, setColour] = useState("Crimson");
  const [qty, setQty] = useState("15");

  // Variant add on edit
  const [vSku, setVSku] = useState("");
  const [vSize, setVSize] = useState("5.5m + Blouse");
  const [vColour, setVColour] = useState("");
  const [vHex, setVHex] = useState("#8C6B38");
  const [vQty, setVQty] = useState("10");

  // Inline media upload / link when editing
  const allMediaQuery = useQuery({
    queryKey: ["admin-all-media"],
    queryFn: fetchAllProductImages,
    enabled: isEdit,
  });
  const productMedia = useMemo(
    () => (allMediaQuery.data || []).filter((m) => m.product_id === id),
    [allMediaQuery.data, id],
  );
  const [inlineFile, setInlineFile] = useState<File | null>(null);
  const [inlineMediaUrl, setInlineMediaUrl] = useState("");
  const [inlineMediaType, setInlineMediaType] = useState<"image" | "video">("image");
  const [inlineMediaAlt, setInlineMediaAlt] = useState("");
  const [mediaBusy, setMediaBusy] = useState(false);

  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!existing) return;
    setName(existing.name);
    setSlug(existing.slug);
    setCategorySlug(existing.categorySlug || "bridal-kanjeevaram");
    setDescription(existing.description);
    setOriginalPrice(String(existing.originalPrice));
    setSellingPrice(String(existing.price));
  }, [existing]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setErr("");
    setMsg("");
    try {
      if (isEdit && id) {
        await updateAdminProduct(id, {
          name,
          category_slug: categorySlug,
          description,
          original_price: Number(originalPrice),
          selling_price: Number(sellingPrice),
          status,
          is_featured: isFeatured,
          is_new_arrival: isNewArrival,
          is_best_seller: isBestSeller,
        });
        setMsg("Product saved and storefront cache refreshed.");
      } else {
        const created = await createAdminProduct({
          category_slug: categorySlug,
          name,
          slug: slug || name.toLowerCase().replace(/[^a-z0-9]+/g, "-"),
          description,
          original_price: Number(originalPrice),
          selling_price: Number(sellingPrice),
          image_url: imageUrl,
          image_alt: imageAlt,
          video_url: videoUrl.trim() || undefined,
          is_featured: isFeatured,
          is_new_arrival: isNewArrival,
          is_best_seller: isBestSeller,
          variants: [
            {
              sku: sku.toUpperCase(),
              size,
              colour,
              quantity: Number(qty),
            },
          ],
        });
        queryClient.invalidateQueries({ queryKey: ["admin-products"] });
        if (created.backendId) {
          navigate(`/admin/products/${created.backendId}/edit`, { replace: true });
          return;
        }
      }
      queryClient.invalidateQueries({ queryKey: ["admin-products"] });
      queryClient.invalidateQueries({ queryKey: ["products"] });
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Unable to save product");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between border-b border-[#D8D2C4] pb-4">
        <div>
          <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
            {isEdit ? "Edit Product" : "New Catalogue Entry"}
          </p>
          <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">
            {isEdit ? existing?.name || "Loading..." : "Create Saree Product"}
          </h1>
        </div>
        <Link to="/admin/products" className="px-4 py-2 border border-[#D8D2C4] bg-white text-xs">
          Back to Products
        </Link>
      </div>

      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 text-xs">{msg}</div>}
      {err && <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs">{err}</div>}

      <form onSubmit={handleSubmit} className="bg-white border border-[#D8D2C4] p-6 space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold uppercase mb-1">Product Name</label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase mb-1">Slug</label>
            <input
              required={!isEdit}
              disabled={isEdit}
              value={slug}
              onChange={(e) => setSlug(e.target.value)}
              placeholder="e.g. royal-emerald-banarasi"
              className="w-full px-3 py-2 border border-[#D8D2C4] text-sm disabled:bg-[#FAF8F4]"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase mb-1">Category</label>
            <select
              value={categorySlug}
              onChange={(e) => setCategorySlug(e.target.value)}
              className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
            >
              {(categoriesQuery.data || []).map((c) => (
                <option key={c.id} value={c.slug}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase mb-1">Collection</label>
            <select
              value={collectionSlug}
              onChange={(e) => setCollectionSlug(e.target.value)}
              className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
            >
              <option value="">None</option>
              {(collectionsQuery.data || []).map((c) => (
                <option key={c.id} value={c.slug}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase mb-1">
              Original Price (INR)
            </label>
            <input
              type="number"
              required
              value={originalPrice}
              onChange={(e) => setOriginalPrice(e.target.value)}
              className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase mb-1">
              Selling Price (INR)
            </label>
            <input
              type="number"
              required
              value={sellingPrice}
              onChange={(e) => setSellingPrice(e.target.value)}
              className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold uppercase mb-1">Description</label>
          <textarea
            required
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
          />
        </div>

        {!isEdit && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 border-t border-[#D8D2C4] pt-4">
            <div>
              <label className="block text-xs font-semibold uppercase mb-1">
                Primary Image URL
              </label>
              <input
                required
                value={imageUrl}
                onChange={(e) => setImageUrl(e.target.value)}
                className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase mb-1">Image Alt Text</label>
              <input
                required
                value={imageAlt}
                onChange={(e) => setImageAlt(e.target.value)}
                className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase mb-1">
                Runway Video URL (Optional)
              </label>
              <input
                value={videoUrl}
                onChange={(e) => setVideoUrl(e.target.value)}
                placeholder="/videos/real-bridal-saree-shoot.mp4"
                className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase mb-1">Initial SKU</label>
              <input
                required
                value={sku}
                onChange={(e) => setSku(e.target.value)}
                className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase mb-1">Size / Length</label>
              <input
                required
                value={size}
                onChange={(e) => setSize(e.target.value)}
                className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-semibold uppercase mb-1">Colour</label>
                <input
                  required
                  value={colour}
                  onChange={(e) => setColour(e.target.value)}
                  className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase mb-1">Stock</label>
                <input
                  type="number"
                  required
                  value={qty}
                  onChange={(e) => setQty(e.target.value)}
                  className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
                />
              </div>
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-6 pt-2">
          {isEdit && (
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value as "active" | "draft" | "archived")}
              className="px-3 py-2 border border-[#D8D2C4] text-xs"
            >
              <option value="active">Active</option>
              <option value="draft">Draft</option>
              <option value="archived">Archived</option>
            </select>
          )}
          <label className="flex items-center gap-2 text-xs">
            <input
              type="checkbox"
              checked={isFeatured}
              onChange={(e) => setIsFeatured(e.target.checked)}
            />
            Featured
          </label>
          <label className="flex items-center gap-2 text-xs">
            <input
              type="checkbox"
              checked={isNewArrival}
              onChange={(e) => setIsNewArrival(e.target.checked)}
            />
            New Arrival
          </label>
          <label className="flex items-center gap-2 text-xs">
            <input
              type="checkbox"
              checked={isBestSeller}
              onChange={(e) => setIsBestSeller(e.target.checked)}
            />
            Best Seller
          </label>
          <button
            type="submit"
            disabled={saving}
            className="ml-auto px-5 py-2.5 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-wider"
          >
            {saving ? "Saving..." : isEdit ? "Update Product" : "Create Product"}
          </button>
        </div>
      </form>

      {isEdit && existing && (
        <div className="bg-white border border-[#D8D2C4] p-6 space-y-4">
          <h2 className="font-serif text-xl text-[#1E2A32]">Size, Colour & SKU Variants</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left border-collapse">
              <thead>
                <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
                  <th className="p-2.5">SKU</th>
                  <th className="p-2.5">Size</th>
                  <th className="p-2.5">Colour</th>
                  <th className="p-2.5">Stock</th>
                  <th className="p-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#D8D2C4]">
                {(existing.variants || []).map((v) => (
                  <tr key={v.id}>
                    <td className="p-2.5 font-mono text-xs">{v.sku}</td>
                    <td className="p-2.5">{v.size}</td>
                    <td className="p-2.5">{v.colour}</td>
                    <td className="p-2.5">{v.availableQuantity}</td>
                    <td className="p-2.5 text-right space-x-2">
                      <button
                        type="button"
                        onClick={async () => {
                          await updateAdminVariant(v.id, { quantity: v.availableQuantity + 5 });
                          queryClient.invalidateQueries({ queryKey: ["admin-products"] });
                        }}
                        className="px-2 py-1 border border-[#D8D2C4] text-xs"
                      >
                        +5 Stock
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await deleteAdminVariant(v.id);
                          queryClient.invalidateQueries({ queryKey: ["admin-products"] });
                        }}
                        className="px-2 py-1 border border-red-200 text-red-700 text-xs"
                      >
                        Remove
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-6 gap-2 pt-3 border-t border-[#D8D2C4]">
            <input
              placeholder="SKU"
              value={vSku}
              onChange={(e) => setVSku(e.target.value)}
              className="px-2.5 py-2 border border-[#D8D2C4] text-xs"
            />
            <input
              placeholder="Size"
              value={vSize}
              onChange={(e) => setVSize(e.target.value)}
              className="px-2.5 py-2 border border-[#D8D2C4] text-xs"
            />
            <input
              placeholder="Colour"
              value={vColour}
              onChange={(e) => setVColour(e.target.value)}
              className="px-2.5 py-2 border border-[#D8D2C4] text-xs"
            />
            <input
              type="color"
              value={vHex}
              onChange={(e) => setVHex(e.target.value)}
              className="h-9 w-full border border-[#D8D2C4] p-1"
            />
            <input
              type="number"
              placeholder="Stock"
              value={vQty}
              onChange={(e) => setVQty(e.target.value)}
              className="px-2.5 py-2 border border-[#D8D2C4] text-xs"
            />
            <button
              type="button"
              onClick={async () => {
                if (!id || !vSku || !vColour) return;
                await addAdminVariant(id, {
                  sku: vSku.toUpperCase(),
                  size: vSize,
                  colour: vColour,
                  colour_hex: vHex,
                  quantity: Number(vQty),
                });
                setVSku("");
                setVColour("");
                queryClient.invalidateQueries({ queryKey: ["admin-products"] });
              }}
              className="px-3 py-2 bg-[#1E2A32] text-white text-xs font-medium"
            >
              Add Variant
            </button>
          </div>
        </div>
      )}

      {isEdit && existing && id && (
        <div className="bg-white border border-[#D8D2C4] p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-serif text-xl text-[#1E2A32]">Images &amp; Runway Videos</h2>
              <p className="text-xs text-[#1E2A32]/65">
                Upload a new photo or MP4 video file, replace primary image, or remove media.
                Changes appear immediately on the customer saree page.
              </p>
            </div>
            <Link
              to="/admin/media"
              className="px-3 py-1.5 border border-[#D8D2C4] text-xs font-medium hover:border-[#8C6B38]"
            >
              Open Full Media Studio
            </Link>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2 border-t border-[#D8D2C4]">
            <div className="space-y-2.5">
              <label className="block text-xs font-semibold uppercase">
                Upload New Image or MP4 Video
              </label>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp,video/mp4,video/webm"
                onChange={(e) => setInlineFile(e.target.files?.[0] || null)}
                className="w-full text-xs"
              />
              <input
                placeholder="Alt text / description (optional)"
                value={inlineMediaAlt}
                onChange={(e) => setInlineMediaAlt(e.target.value)}
                className="w-full px-3 py-2 border border-[#D8D2C4] text-xs"
              />
              <button
                type="button"
                disabled={!inlineFile || mediaBusy}
                onClick={async () => {
                  if (!inlineFile) return;
                  setMediaBusy(true);
                  setErr("");
                  try {
                    await uploadAdminProductMedia(
                      id,
                      inlineFile,
                      inlineMediaAlt || existing.name,
                      productMedia.length,
                    );
                    setInlineFile(null);
                    setInlineMediaAlt("");
                    setMsg("Uploaded media file and updated customer storefront.");
                    queryClient.invalidateQueries({ queryKey: ["admin-all-media"] });
                    queryClient.invalidateQueries({ queryKey: ["admin-products"] });
                    queryClient.invalidateQueries({ queryKey: ["products"] });
                  } catch (error) {
                    setErr(error instanceof Error ? error.message : "Media upload failed");
                  } finally {
                    setMediaBusy(false);
                  }
                }}
                className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-wider flex items-center gap-2 disabled:opacity-50"
              >
                <Upload className="w-3.5 h-3.5" /> {mediaBusy ? "Uploading..." : "Upload File"}
              </button>
            </div>

            <div className="space-y-2.5 lg:border-l lg:border-[#D8D2C4] lg:pl-4">
              <label className="block text-xs font-semibold uppercase">
                Or Link Image / Video Path
              </label>
              <div className="flex gap-2">
                <select
                  value={inlineMediaType}
                  onChange={(e) => setInlineMediaType(e.target.value as "image" | "video")}
                  className="px-2.5 py-2 border border-[#D8D2C4] text-xs"
                >
                  <option value="image">Image</option>
                  <option value="video">Video (MP4)</option>
                </select>
                <input
                  placeholder="/images/... or /videos/real-saree-reel-1.mp4"
                  value={inlineMediaUrl}
                  onChange={(e) => setInlineMediaUrl(e.target.value)}
                  className="flex-1 px-3 py-2 border border-[#D8D2C4] text-xs"
                />
              </div>
              <button
                type="button"
                disabled={!inlineMediaUrl.trim() || mediaBusy}
                onClick={async () => {
                  if (!inlineMediaUrl.trim()) return;
                  setMediaBusy(true);
                  setErr("");
                  try {
                    await addAdminProductMedia(id, {
                      media_type: inlineMediaType,
                      url: inlineMediaUrl.trim(),
                      alt_text: inlineMediaAlt || existing.name,
                      position: productMedia.length,
                    });
                    setInlineMediaUrl("");
                    setInlineMediaAlt("");
                    setMsg("Linked media asset to product.");
                    queryClient.invalidateQueries({ queryKey: ["admin-all-media"] });
                    queryClient.invalidateQueries({ queryKey: ["admin-products"] });
                    queryClient.invalidateQueries({ queryKey: ["products"] });
                  } catch (error) {
                    setErr(error instanceof Error ? error.message : "Failed to link media");
                  } finally {
                    setMediaBusy(false);
                  }
                }}
                className="px-4 py-2 bg-[#1E2A32] text-white text-xs font-semibold uppercase tracking-wider disabled:opacity-50"
              >
                Add Media URL
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-2">
            {productMedia.map((m, idx) => (
              <div key={m.id} className="border border-[#D8D2C4] p-2 bg-[#FAF8F4] space-y-2">
                <div className="relative aspect-[4/5] bg-[#1E2A32] overflow-hidden">
                  {m.media_type === "video" ? (
                    <video
                      src={m.url}
                      muted
                      playsInline
                      autoPlay
                      loop
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <img src={m.url} alt={m.alt_text} className="w-full h-full object-cover" />
                  )}
                  <span className="absolute top-1.5 left-1.5 px-1.5 py-0.5 bg-[#1E2A32] text-white text-[10px]">
                    {m.media_type === "video" ? "Video" : "Photo"} #{idx + 1}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-1">
                  <button
                    type="button"
                    onClick={async () => {
                      await setPrimaryProductImage(m.id);
                      setMsg("Primary storefront image updated.");
                      queryClient.invalidateQueries({ queryKey: ["admin-all-media"] });
                      queryClient.invalidateQueries({ queryKey: ["admin-products"] });
                      queryClient.invalidateQueries({ queryKey: ["products"] });
                    }}
                    className="px-2 py-1 border border-[#D8D2C4] bg-white text-[10px] flex items-center gap-1"
                  >
                    <Star className="w-3 h-3 text-[#8C6B38]" /> Set Primary
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await deleteAdminMedia(m.id);
                      setMsg("Removed media asset.");
                      queryClient.invalidateQueries({ queryKey: ["admin-all-media"] });
                      queryClient.invalidateQueries({ queryKey: ["admin-products"] });
                      queryClient.invalidateQueries({ queryKey: ["products"] });
                    }}
                    className="p-1 border border-red-200 bg-white text-red-700"
                    title="Delete media"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export function AdminImagesStudioPage() {
  const queryClient = useQueryClient();
  const productsQuery = useQuery({ queryKey: ["admin-products"], queryFn: fetchAdminProducts });
  const mediaQuery = useQuery({ queryKey: ["admin-all-media"], queryFn: fetchAllProductImages });

  const [selectedProductId, setSelectedProductId] = useState("");
  const [mediaType, setMediaType] = useState<"image" | "video">("image");
  const [assetUrl, setAssetUrl] = useState("");
  const [altText, setAltText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [notice, setNotice] = useState("");

  const activeProductId = selectedProductId || productsQuery.data?.[0]?.backendId || "";

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["admin-all-media"] });
    queryClient.invalidateQueries({ queryKey: ["admin-products"] });
    queryClient.invalidateQueries({ queryKey: ["products"] });
  };

  const productMedia = useMemo(
    () =>
      (mediaQuery.data || []).filter((m) => !activeProductId || m.product_id === activeProductId),
    [mediaQuery.data, activeProductId],
  );

  const handleMove = async (index: number, delta: -1 | 1) => {
    const target = index + delta;
    if (target < 0 || target >= productMedia.length || !activeProductId) return;
    const reordered = [...productMedia];
    const [moved] = reordered.splice(index, 1);
    reordered.splice(target, 0, moved);
    await reorderProductImages(
      activeProductId,
      reordered.map((item) => item.id),
    );
    refresh();
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Cloudinary & Media Studio
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Image & Video Studio</h1>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-xs">{notice}</div>
      )}

      <div className="bg-white border border-[#D8D2C4] p-6 grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="space-y-3">
          <label className="block text-xs font-semibold uppercase">Select Product</label>
          <select
            value={activeProductId}
            onChange={(e) => setSelectedProductId(e.target.value)}
            className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
          >
            {(productsQuery.data || []).map((p) => (
              <option key={p.slug} value={p.backendId || ""}>
                {p.name}
              </option>
            ))}
          </select>

          <label className="block text-xs font-semibold uppercase pt-2">
            Upload Image / MP4 Video
          </label>
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp,video/mp4,video/webm"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="w-full text-xs"
          />
          <input
            placeholder="Alt text description"
            value={altText}
            onChange={(e) => setAltText(e.target.value)}
            className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
          />
          <button
            type="button"
            disabled={!file || !activeProductId}
            onClick={async () => {
              if (!file || !activeProductId) return;
              await uploadAdminProductMedia(
                activeProductId,
                file,
                altText || file.name,
                productMedia.length,
              );
              setFile(null);
              setNotice("Uploaded media asset and updated PostgreSQL.");
              refresh();
            }}
            className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase tracking-wider flex items-center gap-2 disabled:opacity-50"
          >
            <Upload className="w-3.5 h-3.5" /> Upload Asset
          </button>
        </div>

        <div className="space-y-3 border-t lg:border-t-0 lg:border-l border-[#D8D2C4] lg:pl-6 pt-4 lg:pt-0">
          <label className="block text-xs font-semibold uppercase">
            Attach Existing / Video URL
          </label>
          <select
            value={mediaType}
            onChange={(e) => setMediaType(e.target.value as "image" | "video")}
            className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
          >
            <option value="image">Image</option>
            <option value="video">Video (MP4 / WebM)</option>
          </select>
          <input
            placeholder="/images/... or /videos/real-saree-reel-1.mp4"
            value={assetUrl}
            onChange={(e) => setAssetUrl(e.target.value)}
            className="w-full px-3 py-2 border border-[#D8D2C4] text-sm"
          />
          <button
            type="button"
            disabled={!assetUrl || !activeProductId}
            onClick={async () => {
              if (!assetUrl || !activeProductId) return;
              await addAdminProductMedia(activeProductId, {
                media_type: mediaType,
                url: assetUrl,
                alt_text: altText || "Saree showcase asset",
                position: productMedia.length,
              });
              setAssetUrl("");
              setNotice("Linked media URL to product.");
              refresh();
            }}
            className="px-4 py-2 bg-[#1E2A32] text-white text-xs font-semibold uppercase tracking-wider"
          >
            Link Media URL
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-4 gap-4">
        {productMedia.map((m, idx) => (
          <div key={m.id} className="bg-white border border-[#D8D2C4] p-3 flex flex-col gap-2">
            <div className="relative aspect-[4/5] bg-[#FAF8F4] overflow-hidden border border-[#D8D2C4]">
              {m.media_type === "video" ? (
                <video src={m.url} controls muted className="w-full h-full object-cover" />
              ) : (
                <img src={m.url} alt={m.alt_text} className="w-full h-full object-cover" />
              )}
              <span className="absolute top-2 left-2 px-2 py-0.5 bg-[#1E2A32] text-white text-[10px] uppercase flex items-center gap-1">
                {m.media_type === "video" ? (
                  <Film className="w-3 h-3" />
                ) : (
                  <ImageIcon className="w-3 h-3" />
                )}
                #{m.position + 1}
              </span>
            </div>
            <p className="text-xs font-medium truncate">{m.product_name}</p>
            <input
              defaultValue={m.alt_text}
              onBlur={async (e) => {
                if (e.target.value !== m.alt_text) {
                  await updateAdminMedia(m.id, { alt_text: e.target.value });
                  refresh();
                }
              }}
              className="px-2 py-1 border border-[#D8D2C4] text-xs"
            />
            <div className="flex items-center justify-between gap-1 pt-1">
              <button
                type="button"
                onClick={async () => {
                  await setPrimaryProductImage(m.id);
                  setNotice("Primary display asset updated.");
                  refresh();
                }}
                className="px-2 py-1 border border-[#D8D2C4] text-[11px] flex items-center gap-1 hover:border-[#8C6B38]"
              >
                <Star className="w-3 h-3 text-[#8C6B38]" /> Primary
              </button>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => handleMove(idx, -1)}
                  className="p-1 border border-[#D8D2C4]"
                >
                  <ArrowUp className="w-3 h-3" />
                </button>
                <button
                  type="button"
                  onClick={() => handleMove(idx, 1)}
                  className="p-1 border border-[#D8D2C4]"
                >
                  <ArrowDown className="w-3 h-3" />
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await deleteAdminMedia(m.id);
                    refresh();
                  }}
                  className="p-1 border border-red-200 text-red-700"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AdminPricingPage() {
  const queryClient = useQueryClient();
  const productsQuery = useQuery({ queryKey: ["admin-products"], queryFn: fetchAdminProducts });
  const historyQuery = useQuery({
    queryKey: ["admin-price-history"],
    queryFn: () => fetchPriceHistory(),
  });

  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkType, setBulkType] = useState<
    "percent_discount" | "fixed_discount" | "percent_increase"
  >("percent_discount");
  const [bulkValue, setBulkValue] = useState("10");
  const [bulkReason, setBulkReason] = useState("Seasonal festive atelier adjustment");
  const [notice, setNotice] = useState("");

  const [editing, setEditing] = useState<
    Record<string, { orig: string; sell: string; reason: string }>
  >({});

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["admin-products"] });
    queryClient.invalidateQueries({ queryKey: ["admin-price-history"] });
    queryClient.invalidateQueries({ queryKey: ["products"] });
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Margin & Promotions
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Live Price Management</h1>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-xs">{notice}</div>
      )}

      {/* Bulk Pricing Bar */}
      <div className="bg-white border border-[#D8D2C4] p-4 flex flex-wrap items-center gap-3">
        <span className="text-xs font-semibold uppercase">
          Bulk Adjust ({selectedIds.length} selected):
        </span>
        <select
          value={bulkType}
          onChange={(e) =>
            setBulkType(
              e.target.value as "percent_discount" | "fixed_discount" | "percent_increase",
            )
          }
          className="px-3 py-1.5 border border-[#D8D2C4] text-xs"
        >
          <option value="percent_discount">% Discount off Original</option>
          <option value="fixed_discount">Flat ₹ Off Selling</option>
          <option value="percent_increase">% Price Increase</option>
        </select>
        <input
          type="number"
          value={bulkValue}
          onChange={(e) => setBulkValue(e.target.value)}
          className="w-24 px-2.5 py-1.5 border border-[#D8D2C4] text-xs"
        />
        <input
          value={bulkReason}
          onChange={(e) => setBulkReason(e.target.value)}
          placeholder="Reason for audit history"
          className="flex-1 min-w-[200px] px-2.5 py-1.5 border border-[#D8D2C4] text-xs"
        />
        <button
          type="button"
          disabled={!selectedIds.length}
          onClick={async () => {
            if (!window.confirm(`Apply price update to ${selectedIds.length} products?`)) return;
            await bulkAdjustPrices({
              product_ids: selectedIds,
              adjustment_type: bulkType,
              value: Number(bulkValue),
              reason: bulkReason,
            });
            setNotice(`Updated prices for ${selectedIds.length} products.`);
            setSelectedIds([]);
            refresh();
          }}
          className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase disabled:opacity-50"
        >
          Apply Bulk Update
        </button>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-sm text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
              <th className="p-3 w-8"></th>
              <th className="p-3">Product</th>
              <th className="p-3">Original (₹)</th>
              <th className="p-3">Selling (₹)</th>
              <th className="p-3">Audit Reason</th>
              <th className="p-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {(productsQuery.data || []).map((p) => {
              const pid = p.backendId || p.slug;
              const draft = editing[pid] || {
                orig: String(p.originalPrice),
                sell: String(p.price),
                reason: "Direct price update",
              };
              const checked = p.backendId ? selectedIds.includes(p.backendId) : false;
              return (
                <tr key={pid}>
                  <td className="p-3">
                    {p.backendId && (
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setSelectedIds((prev) =>
                            e.target.checked
                              ? [...prev, p.backendId!]
                              : prev.filter((x) => x !== p.backendId),
                          )
                        }
                      />
                    )}
                  </td>
                  <td className="p-3 font-medium">{p.name}</td>
                  <td className="p-3">
                    <input
                      type="number"
                      value={draft.orig}
                      onChange={(e) =>
                        setEditing({ ...editing, [pid]: { ...draft, orig: e.target.value } })
                      }
                      className="w-28 px-2 py-1 border border-[#D8D2C4] text-xs"
                    />
                  </td>
                  <td className="p-3">
                    <input
                      type="number"
                      value={draft.sell}
                      onChange={(e) =>
                        setEditing({ ...editing, [pid]: { ...draft, sell: e.target.value } })
                      }
                      className="w-28 px-2 py-1 border border-[#D8D2C4] text-xs"
                    />
                  </td>
                  <td className="p-3">
                    <input
                      value={draft.reason}
                      onChange={(e) =>
                        setEditing({ ...editing, [pid]: { ...draft, reason: e.target.value } })
                      }
                      className="w-full px-2 py-1 border border-[#D8D2C4] text-xs"
                    />
                  </td>
                  <td className="p-3 text-right">
                    {p.backendId && (
                      <button
                        type="button"
                        onClick={async () => {
                          await updateProductPrice(p.backendId!, {
                            original_price: Number(draft.orig),
                            selling_price: Number(draft.sell),
                            reason: draft.reason,
                          });
                          setNotice(`Saved new pricing for ${p.name}.`);
                          refresh();
                        }}
                        className="px-3 py-1.5 bg-[#1E2A32] text-white text-xs"
                      >
                        Save Price
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="bg-white border border-[#D8D2C4] p-5">
        <h2 className="font-serif text-xl text-[#1E2A32] mb-3">Price Change Audit History</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left border-collapse">
            <thead>
              <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] uppercase">
                <th className="p-2.5">Product</th>
                <th className="p-2.5">Selling Price Change</th>
                <th className="p-2.5">Original Price Change</th>
                <th className="p-2.5">Reason</th>
                <th className="p-2.5">Changed By</th>
                <th className="p-2.5">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#D8D2C4]">
              {(historyQuery.data || []).map((row) => (
                <tr key={row.id}>
                  <td className="p-2.5 font-medium">{row.product_name || row.product_id}</td>
                  <td className="p-2.5">
                    {formatPrice(Number(row.previous_selling_price))} &rarr;{" "}
                    <strong className="text-[#8C6B38]">
                      {formatPrice(Number(row.new_selling_price))}
                    </strong>
                  </td>
                  <td className="p-2.5">
                    {formatPrice(Number(row.previous_original_price))} &rarr;{" "}
                    {formatPrice(Number(row.new_original_price))}
                  </td>
                  <td className="p-2.5">{row.reason || "—"}</td>
                  <td className="p-2.5">{row.admin_email || "Staff"}</td>
                  <td className="p-2.5">{new Date(row.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
