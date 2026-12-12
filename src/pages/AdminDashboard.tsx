import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Film,
  Image as ImageIcon,
  Layers,
  Package,
  Pencil,
  Plus,
  RotateCcw,
  SlidersHorizontal,
  Tag,
  Trash2,
  Upload,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Navigate } from "react-router";
import {
  addAdminProductMedia,
  addAdminVariant,
  archiveAdminProduct,
  createAdminCoupon,
  createAdminProduct,
  deactivateAdminCoupon,
  deleteAdminMedia,
  deleteAdminVariant,
  fetchAdminCoupons,
  fetchAdminDashboard,
  fetchAdminInventory,
  fetchAdminOrders,
  fetchAdminProducts,
  fetchAdminRefunds,
  fetchCategories,
  processAdminRefund,
  updateAdminInventory,
  updateAdminMedia,
  updateAdminOrder,
  updateAdminProduct,
  updateAdminRefund,
  updateAdminVariant,
  uploadAdminProductMedia,
} from "../api/commerce";
import { formatPrice, type ProductVariantView } from "../data/catalog";
import { useAuth } from "../state/auth";

export function AdminDashboard() {
  const { user, loading } = useAuth();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<
    "catalog" | "media" | "inventory" | "orders" | "coupons" | "refunds"
  >("catalog");
  const [selectedSlug, setSelectedSlug] = useState<string>("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  // Catalog Product edit state
  const [prodName, setProdName] = useState("");
  const [prodCategory, setProdCategory] = useState("");
  const [prodOrigPrice, setProdOrigPrice] = useState("");
  const [prodSellPrice, setProdSellPrice] = useState("");
  const [prodDesc, setProdDesc] = useState("");
  const [prodFeatured, setProdFeatured] = useState(false);

  // New Variant / Size state
  const [newSku, setNewSku] = useState("");
  const [newSize, setNewSize] = useState("");
  const [newColour, setNewColour] = useState("");
  const [newVarPrice, setNewVarPrice] = useState("");
  const [newVarQty, setNewVarQty] = useState(10);

  // Edit Variant state
  const [editingVariantId, setEditingVariantId] = useState<string | null>(null);
  const [editVarSize, setEditVarSize] = useState("");
  const [editVarColour, setEditVarColour] = useState("");
  const [editVarPrice, setEditVarPrice] = useState("");
  const [editVarQty, setEditVarQty] = useState(0);

  // Create New Product toggle & state
  const [showCreateProd, setShowCreateProd] = useState(false);
  const [createName, setCreateName] = useState("");
  const [createSlug, setCreateSlug] = useState("");
  const [createCat, setCreateCat] = useState("bridal-kanjeevaram");
  const [createOrigPrice, setCreateOrigPrice] = useState("25000");
  const [createSellPrice, setCreateSellPrice] = useState("21900");
  const [createImgUrl, setCreateImgUrl] = useState("/images/real-bridal-crimson.jpg");
  const [createVideoUrl, setCreateVideoUrl] = useState("");
  const [createDesc, setCreateDesc] = useState("");
  const [createSku, setCreateSku] = useState("");
  const [createSize, setCreateSize] = useState("5.5m + Blouse");
  const [createColour, setCreateColour] = useState("Crimson Gold");
  const [createQty, setCreateQty] = useState(12);

  // Media form state
  const [mediaType, setMediaType] = useState<"image" | "video">("image");
  const [mediaUrl, setMediaUrl] = useState("");
  const [posterUrl, setPosterUrl] = useState("");
  const [altText, setAltText] = useState("");
  const [position, setPosition] = useState(0);
  const [uploading, setUploading] = useState(false);

  // Edit Media state
  const [editingMediaId, setEditingMediaId] = useState<string | null>(null);
  const [editAlt, setEditAlt] = useState("");
  const [editUrl, setEditUrl] = useState("");
  const [editPos, setEditPos] = useState(0);

  // Coupon form state
  const [couponCode, setCouponCode] = useState("");
  const [couponType, setCouponType] = useState<"percent" | "flat">("percent");
  const [couponValue, setCouponValue] = useState("10");
  const [couponMin, setCouponMin] = useState("10000");
  const [couponMax, setCouponMax] = useState("5000");

  const isAdmin = Boolean(user?.roles.includes("admin"));

  const dashboardQuery = useQuery({
    queryKey: ["admin-dashboard"],
    queryFn: fetchAdminDashboard,
    enabled: isAdmin,
  });
  const categoriesQuery = useQuery({
    queryKey: ["categories"],
    queryFn: fetchCategories,
    enabled: isAdmin,
  });
  const productsQuery = useQuery({
    queryKey: ["admin-products"],
    queryFn: fetchAdminProducts,
    enabled: isAdmin,
  });
  const inventoryQuery = useQuery({
    queryKey: ["admin-inventory"],
    queryFn: fetchAdminInventory,
    enabled: isAdmin && tab === "inventory",
  });
  const ordersQuery = useQuery({
    queryKey: ["admin-orders"],
    queryFn: fetchAdminOrders,
    enabled: isAdmin && tab === "orders",
  });
  const couponsQuery = useQuery({
    queryKey: ["admin-coupons"],
    queryFn: fetchAdminCoupons,
    enabled: isAdmin && tab === "coupons",
  });
  const refundsQuery = useQuery({
    queryKey: ["admin-refunds"],
    queryFn: fetchAdminRefunds,
    enabled: isAdmin && tab === "refunds",
  });

  const allProducts = productsQuery.data || [];
  const activeProduct = allProducts.find((p) => p.slug === selectedSlug) || allProducts[0];

  useEffect(() => {
    if (!activeProduct) return;
    setProdName(activeProduct.name);
    setProdCategory(activeProduct.categorySlug);
    setProdOrigPrice(String(activeProduct.originalPrice));
    setProdSellPrice(String(activeProduct.price));
    setProdDesc(activeProduct.description);
    setProdFeatured(Boolean(activeProduct.badge));
  }, [activeProduct]);

  if (loading) return <div className="simple-page">Checking administrator permissions…</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (!isAdmin) {
    return (
      <div className="simple-page">
        <p className="eyebrow">ACCESS DENIED</p>
        <h1>Administrator access only.</h1>
        <p>
          Managing saree prices, sizes, images, videos, and inventory is restricted strictly to
          authorized VAEL administrators.
        </p>
      </div>
    );
  }

  const notify = (msg: string) => {
    setError("");
    setNotice(msg);
  };
  const fail = (err: unknown) => {
    setNotice("");
    setError(err instanceof Error ? err.message : "Operation failed");
  };

  const refreshAll = async () => {
    await queryClient.invalidateQueries({ queryKey: ["admin-products"] });
    await queryClient.invalidateQueries({ queryKey: ["products"] });
    await queryClient.invalidateQueries({ queryKey: ["product"] });
    await queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
    await queryClient.invalidateQueries({ queryKey: ["admin-inventory"] });
  };

  const handleSaveProduct = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!activeProduct?.backendId) return;
    try {
      await updateAdminProduct(activeProduct.backendId, {
        name: prodName,
        category_slug: prodCategory,
        original_price: Number(prodOrigPrice),
        selling_price: Number(prodSellPrice),
        description: prodDesc,
        is_featured: prodFeatured,
      });
      await refreshAll();
      notify(`Updated pricing & details for ${prodName}.`);
    } catch (err) {
      fail(err);
    }
  };

  const handleAddVariant = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!activeProduct?.backendId) return;
    try {
      await addAdminVariant(activeProduct.backendId, {
        sku: newSku,
        size: newSize,
        colour: newColour || activeProduct.colours[0] || "Signature",
        price_override: newVarPrice ? Number(newVarPrice) : null,
        quantity: newVarQty,
      });
      setNewSku("");
      setNewSize("");
      setNewColour("");
      setNewVarPrice("");
      setNewVarQty(10);
      await refreshAll();
      notify(`Added size variant to ${activeProduct.name}.`);
    } catch (err) {
      fail(err);
    }
  };

  const startEditVariant = (v: ProductVariantView) => {
    setEditingVariantId(v.id);
    setEditVarSize(v.size);
    setEditVarColour(v.colour);
    setEditVarPrice(
      v.priceOverride !== null && v.priceOverride !== undefined ? String(v.priceOverride) : "",
    );
    setEditVarQty(v.availableQuantity);
  };

  const handleSaveVariant = async (variantId: string) => {
    try {
      await updateAdminVariant(variantId, {
        size: editVarSize,
        colour: editVarColour,
        price_override: editVarPrice.trim() ? Number(editVarPrice) : null,
        clear_price_override: !editVarPrice.trim(),
        quantity: editVarQty,
      });
      setEditingVariantId(null);
      await refreshAll();
      notify("Size, variant price, and stock updated.");
    } catch (err) {
      fail(err);
    }
  };

  const handleDeleteVariant = async (variantId: string) => {
    try {
      await deleteAdminVariant(variantId);
      await refreshAll();
      notify("Size variant removed.");
    } catch (err) {
      fail(err);
    }
  };

  const handleCreateProduct = async (event: React.FormEvent) => {
    event.preventDefault();
    try {
      const created = await createAdminProduct({
        category_slug: createCat,
        name: createName,
        slug: createSlug,
        description: createDesc,
        original_price: Number(createOrigPrice),
        selling_price: Number(createSellPrice),
        image_url: createImgUrl,
        image_alt: createName,
        video_url: createVideoUrl.trim() || undefined,
        variants: [
          {
            sku: createSku,
            size: createSize,
            colour: createColour,
            quantity: createQty,
          },
        ],
      });
      setShowCreateProd(false);
      setSelectedSlug(created.slug);
      setCreateName("");
      setCreateSlug("");
      setCreateDesc("");
      setCreateSku("");
      await refreshAll();
      notify(`Created new saree: ${created.name}`);
    } catch (err) {
      fail(err);
    }
  };

  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file || !activeProduct?.backendId) return;
    setUploading(true);
    try {
      await uploadAdminProductMedia(
        activeProduct.backendId,
        file,
        altText || `${activeProduct.name} media`,
        position,
        posterUrl || activeProduct.image,
      );
      setAltText("");
      await refreshAll();
      notify(`Uploaded ${file.name} to ${activeProduct.name}.`);
    } catch (err) {
      fail(err);
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  };

  const handleAddMediaUrl = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!activeProduct?.backendId || !mediaUrl.trim()) return;
    try {
      await addAdminProductMedia(activeProduct.backendId, {
        media_type: mediaType,
        url: mediaUrl.trim(),
        poster_url: posterUrl.trim() || undefined,
        alt_text: altText.trim() || activeProduct.name,
        position,
      });
      setMediaUrl("");
      setAltText("");
      await refreshAll();
      notify(`Added ${mediaType} to ${activeProduct.name}.`);
    } catch (err) {
      fail(err);
    }
  };

  const handleSaveEditMedia = async (mediaId: string) => {
    try {
      await updateAdminMedia(mediaId, {
        url: editUrl,
        alt_text: editAlt,
        position: editPos,
      });
      setEditingMediaId(null);
      await refreshAll();
      notify("Media asset updated.");
    } catch (err) {
      fail(err);
    }
  };

  const handleDeleteMedia = async (mediaId: string) => {
    try {
      await deleteAdminMedia(mediaId);
      await refreshAll();
      notify("Media asset permanently removed.");
    } catch (err) {
      fail(err);
    }
  };

  return (
    <div className="admin-page">
      <div className="admin-header">
        <div>
          <p className="eyebrow">ADMINISTRATION · ROLE VERIFIED</p>
          <h1>VAEL Atelier Console</h1>
        </div>
        <div className="admin-tabs">
          <button className={tab === "catalog" ? "active" : ""} onClick={() => setTab("catalog")}>
            <SlidersHorizontal size={14} /> Sarees, Price & Sizes
          </button>
          <button className={tab === "media" ? "active" : ""} onClick={() => setTab("media")}>
            <Film size={14} /> Images & Videos
          </button>
          <button
            className={tab === "inventory" ? "active" : ""}
            onClick={() => setTab("inventory")}
          >
            <Layers size={14} /> Stock
          </button>
          <button className={tab === "orders" ? "active" : ""} onClick={() => setTab("orders")}>
            <Package size={14} /> Orders
          </button>
          <button className={tab === "coupons" ? "active" : ""} onClick={() => setTab("coupons")}>
            <Tag size={14} /> Coupons
          </button>
          <button className={tab === "refunds" ? "active" : ""} onClick={() => setTab("refunds")}>
            <RotateCcw size={14} /> Refunds
          </button>
        </div>
      </div>

      {dashboardQuery.data && (
        <div className="admin-kpis">
          <div>
            <span>Active Sarees</span>
            <strong>{dashboardQuery.data.active_products}</strong>
          </div>
          <div>
            <span>Customers</span>
            <strong>{dashboardQuery.data.total_customers}</strong>
          </div>
          <div>
            <span>Total Orders</span>
            <strong>{dashboardQuery.data.total_orders}</strong>
          </div>
          <div>
            <span>Paid Revenue</span>
            <strong>{formatPrice(Number(dashboardQuery.data.paid_revenue))}</strong>
          </div>
          <div>
            <span>Low Stock SKUs</span>
            <strong>{dashboardQuery.data.low_stock_variants}</strong>
          </div>
        </div>
      )}

      {notice && (
        <p className="form-success" style={{ marginBottom: 18 }}>
          {notice}
        </p>
      )}
      {error && (
        <p className="form-error" style={{ marginBottom: 18 }}>
          {error}
        </p>
      )}

      {(tab === "catalog" || tab === "media") && (
        <div
          className="admin-toolbar"
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "end",
            flexWrap: "wrap",
            gap: 16,
          }}
        >
          <label>
            Select Saree Product
            <select
              value={activeProduct?.slug || ""}
              onChange={(e) => setSelectedSlug(e.target.value)}
            >
              {allProducts.map((p) => (
                <option key={p.slug} value={p.slug}>
                  {p.name} — {formatPrice(p.price)} ({p.variants?.length || 0} sizes ·{" "}
                  {p.media?.length || 0} media)
                </option>
              ))}
            </select>
          </label>
          {tab === "catalog" && (
            <button
              type="button"
              className="button dark"
              onClick={() => setShowCreateProd((v) => !v)}
            >
              <Plus size={14} /> {showCreateProd ? "Close New Saree Form" : "Add New Saree"}
            </button>
          )}
        </div>
      )}

      {tab === "catalog" && showCreateProd && (
        <section className="admin-section admin-create-box">
          <h2>Create New Saree</h2>
          <form className="account-form" onSubmit={handleCreateProduct}>
            <label>
              Saree Name
              <input value={createName} onChange={(e) => setCreateName(e.target.value)} required />
            </label>
            <label>
              URL Slug
              <input
                value={createSlug}
                onChange={(e) => setCreateSlug(e.target.value)}
                placeholder="banarasi-silk-ivory"
                required
              />
            </label>
            <label>
              Category
              <select value={createCat} onChange={(e) => setCreateCat(e.target.value)}>
                {(categoriesQuery.data || []).map((c) => (
                  <option key={c.slug} value={c.slug}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Original Price (INR)
              <input
                type="number"
                value={createOrigPrice}
                onChange={(e) => setCreateOrigPrice(e.target.value)}
                required
              />
            </label>
            <label>
              Selling Price (INR)
              <input
                type="number"
                value={createSellPrice}
                onChange={(e) => setCreateSellPrice(e.target.value)}
                required
              />
            </label>
            <label>
              Primary Image URL
              <input
                value={createImgUrl}
                onChange={(e) => setCreateImgUrl(e.target.value)}
                required
              />
            </label>
            <label>
              Optional Video URL
              <input
                value={createVideoUrl}
                onChange={(e) => setCreateVideoUrl(e.target.value)}
                placeholder="/videos/real-saree-reel-1.mp4"
              />
            </label>
            <label>
              Initial Size / Drape
              <input value={createSize} onChange={(e) => setCreateSize(e.target.value)} required />
            </label>
            <label>
              Initial SKU
              <input
                value={createSku}
                onChange={(e) => setCreateSku(e.target.value)}
                placeholder="VAEL-NEW-01"
                required
              />
            </label>
            <label>
              Colour
              <input
                value={createColour}
                onChange={(e) => setCreateColour(e.target.value)}
                required
              />
            </label>
            <label>
              Initial Stock
              <input
                type="number"
                value={createQty}
                onChange={(e) => setCreateQty(Number(e.target.value))}
                required
              />
            </label>
            <label className="wide">
              Description
              <input value={createDesc} onChange={(e) => setCreateDesc(e.target.value)} required />
            </label>
            <button className="button dark">
              <Plus size={14} /> Create Saree
            </button>
          </form>
        </section>
      )}

      {tab === "catalog" && activeProduct && (
        <section className="admin-section">
          <div className="admin-media-layout">
            <div>
              <h2>Edit Details & Pricing — {activeProduct.name}</h2>
              <form className="account-form" onSubmit={handleSaveProduct}>
                <label>
                  Saree Name
                  <input value={prodName} onChange={(e) => setProdName(e.target.value)} required />
                </label>
                <label>
                  Category
                  <select value={prodCategory} onChange={(e) => setProdCategory(e.target.value)}>
                    {(categoriesQuery.data || []).map((c) => (
                      <option key={c.slug} value={c.slug}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Original Price / MRP (₹)
                  <input
                    type="number"
                    min={0}
                    value={prodOrigPrice}
                    onChange={(e) => setProdOrigPrice(e.target.value)}
                    required
                  />
                </label>
                <label>
                  Selling Price (₹)
                  <input
                    type="number"
                    min={0}
                    value={prodSellPrice}
                    onChange={(e) => setProdSellPrice(e.target.value)}
                    required
                  />
                </label>
                <label className="wide">
                  Description
                  <input value={prodDesc} onChange={(e) => setProdDesc(e.target.value)} required />
                </label>
                <div style={{ display: "flex", gap: 12 }}>
                  <button className="button dark">
                    <Check size={14} /> Save Price & Details
                  </button>
                  <button
                    type="button"
                    className="button text-button"
                    style={{ borderColor: "#9e2a2b", color: "#9e2a2b" }}
                    onClick={async () => {
                      if (!activeProduct.backendId) return;
                      await archiveAdminProduct(activeProduct.backendId);
                      await refreshAll();
                      notify(`Archived ${activeProduct.name}.`);
                    }}
                  >
                    <Trash2 size={14} /> Archive Saree
                  </button>
                </div>
              </form>

              <h2 style={{ marginTop: 42 }}>Sizes, Drapes & Variant Pricing</h2>
              <div className="admin-table">
                {(activeProduct.variants || []).map((v) => (
                  <div className="admin-row" key={v.id}>
                    {editingVariantId === v.id ? (
                      <div className="admin-variant-edit-row">
                        <input
                          value={editVarSize}
                          onChange={(e) => setEditVarSize(e.target.value)}
                          placeholder="Size / Drape"
                        />
                        <input
                          value={editVarColour}
                          onChange={(e) => setEditVarColour(e.target.value)}
                          placeholder="Colour"
                        />
                        <input
                          type="number"
                          value={editVarPrice}
                          onChange={(e) => setEditVarPrice(e.target.value)}
                          placeholder="Price override (blank = base)"
                        />
                        <input
                          type="number"
                          value={editVarQty}
                          onChange={(e) => setEditVarQty(Number(e.target.value))}
                          placeholder="Stock"
                        />
                        <button type="button" onClick={() => void handleSaveVariant(v.id)}>
                          Save
                        </button>
                        <button type="button" onClick={() => setEditingVariantId(null)}>
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <>
                        <div>
                          <strong>
                            {v.size} · {v.colour}
                          </strong>
                          <small>
                            SKU: {v.sku} · Price:{" "}
                            {formatPrice(v.priceOverride ?? activeProduct.price)} · Stock:{" "}
                            <strong>{v.availableQuantity}</strong>
                          </small>
                        </div>
                        <div className="admin-row-actions" style={{ display: "flex", gap: 8 }}>
                          <button type="button" onClick={() => startEditVariant(v)}>
                            <Pencil size={12} /> Edit Size / Price / Stock
                          </button>
                          <button
                            type="button"
                            style={{ borderColor: "#9e2a2b", color: "#9e2a2b" }}
                            onClick={() => void handleDeleteVariant(v.id)}
                          >
                            <Trash2 size={12} /> Remove
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <aside className="admin-media-form">
              <h3>Add Size / Variant</h3>
              <form className="auth-form" onSubmit={handleAddVariant}>
                <label>
                  Size / Drape Label
                  <input
                    value={newSize}
                    onChange={(e) => setNewSize(e.target.value)}
                    placeholder="Pre-Draped XL"
                    required
                  />
                </label>
                <label>
                  SKU
                  <input
                    value={newSku}
                    onChange={(e) => setNewSku(e.target.value)}
                    placeholder="VAEL-SKU-XL"
                    required
                  />
                </label>
                <label>
                  Colour
                  <input
                    value={newColour}
                    onChange={(e) => setNewColour(e.target.value)}
                    placeholder={activeProduct.colours[0] || "Crimson"}
                  />
                </label>
                <label>
                  Variant Price Override (₹, optional)
                  <input
                    type="number"
                    value={newVarPrice}
                    onChange={(e) => setNewVarPrice(e.target.value)}
                    placeholder={`Base: ${activeProduct.price}`}
                  />
                </label>
                <label>
                  Stock Quantity
                  <input
                    type="number"
                    min={0}
                    value={newVarQty}
                    onChange={(e) => setNewVarQty(Number(e.target.value))}
                    required
                  />
                </label>
                <button className="button dark full">
                  <Plus size={14} /> Add Size Variant
                </button>
              </form>
            </aside>
          </div>
        </section>
      )}

      {tab === "media" && activeProduct && (
        <section className="admin-section">
          <div className="admin-media-layout">
            <div>
              <h2>Images & Videos — {activeProduct.name}</h2>
              <div className="admin-media-grid">
                {(activeProduct.media || []).map((m) => (
                  <article className="admin-media-card" key={m.id}>
                    <div className="admin-media-preview">
                      {m.mediaType === "video" ? (
                        <video src={m.url} poster={m.posterUrl || undefined} controls muted />
                      ) : (
                        <img src={m.url} alt={m.altText} />
                      )}
                      <span className="media-type-pill">
                        {m.mediaType === "video" ? <Film size={11} /> : <ImageIcon size={11} />}
                        {m.mediaType.toUpperCase()} · #{m.position}
                      </span>
                    </div>
                    {editingMediaId === m.id ? (
                      <div className="admin-media-edit">
                        <input
                          value={editUrl}
                          onChange={(e) => setEditUrl(e.target.value)}
                          placeholder="Media URL"
                        />
                        <input
                          value={editAlt}
                          onChange={(e) => setEditAlt(e.target.value)}
                          placeholder="Caption / Alt text"
                        />
                        <input
                          type="number"
                          value={editPos}
                          onChange={(e) => setEditPos(Number(e.target.value))}
                          placeholder="Order position"
                        />
                        <div className="admin-media-actions">
                          <button type="button" onClick={() => void handleSaveEditMedia(m.id)}>
                            Save
                          </button>
                          <button type="button" onClick={() => setEditingMediaId(null)}>
                            Cancel
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="admin-media-meta">
                        <p>{m.altText}</p>
                        <small>{m.url}</small>
                        <div className="admin-media-actions">
                          <button
                            type="button"
                            onClick={() => {
                              setEditingMediaId(m.id);
                              setEditUrl(m.url);
                              setEditAlt(m.altText);
                              setEditPos(m.position);
                            }}
                          >
                            <Pencil size={12} /> Update
                          </button>
                          <button
                            type="button"
                            className="danger"
                            onClick={() => void handleDeleteMedia(m.id)}
                          >
                            <Trash2 size={12} /> Remove
                          </button>
                        </div>
                      </div>
                    )}
                  </article>
                ))}
              </div>
            </div>

            <aside className="admin-media-form">
              <h3>Upload Image or Video File</h3>
              <p>Supports JPG, PNG, WebP (15 MB) and MP4, WebM, MOV (80 MB).</p>
              <label className="upload-drop">
                <Upload size={16} />
                <span>{uploading ? "Uploading…" : "Choose image or video file"}</span>
                <input
                  type="file"
                  accept="image/*,video/mp4,video/webm,video/quicktime"
                  onChange={handleFileUpload}
                  disabled={uploading}
                />
              </label>

              <hr style={{ margin: "22px 0", borderColor: "var(--line)" }} />

              <h3>Or Attach Media URL</h3>
              <form className="auth-form" onSubmit={handleAddMediaUrl}>
                <label>
                  Type
                  <select
                    value={mediaType}
                    onChange={(e) => setMediaType(e.target.value as "image" | "video")}
                  >
                    <option value="image">Image</option>
                    <option value="video">Video</option>
                  </select>
                </label>
                <label>
                  Media URL
                  <input
                    value={mediaUrl}
                    onChange={(e) => setMediaUrl(e.target.value)}
                    placeholder="/videos/real-bridal-saree-shoot.mp4"
                    required
                  />
                </label>
                {mediaType === "video" && (
                  <label>
                    Poster Image URL (shown before Play)
                    <input
                      value={posterUrl}
                      onChange={(e) => setPosterUrl(e.target.value)}
                      placeholder={activeProduct.image}
                    />
                  </label>
                )}
                <label>
                  Caption / Alt Text
                  <input
                    value={altText}
                    onChange={(e) => setAltText(e.target.value)}
                    placeholder={`${activeProduct.name} showcase`}
                  />
                </label>
                <label>
                  Position
                  <input
                    type="number"
                    value={position}
                    onChange={(e) => setPosition(Number(e.target.value))}
                  />
                </label>
                <button className="button dark full">
                  <Plus size={14} /> Add {mediaType}
                </button>
              </form>
            </aside>
          </div>
        </section>
      )}

      {tab === "inventory" && (
        <section className="admin-section">
          <h2>Variant Stock Levels</h2>
          <div className="admin-table">
            {(inventoryQuery.data || []).map((inv) => (
              <div className="admin-row" key={inv.variant_id}>
                <div>
                  <strong>{inv.product_name}</strong>
                  <small>
                    {inv.sku} · {inv.size} · {inv.colour}
                  </small>
                </div>
                <div>
                  <span>
                    Available: <strong>{inv.available_quantity}</strong> (Reserved:{" "}
                    {inv.reserved_quantity})
                  </span>
                </div>
                <div className="admin-row-actions">
                  <button
                    type="button"
                    onClick={async () => {
                      await updateAdminInventory(inv.variant_id, inv.quantity + 5, "restock");
                      await inventoryQuery.refetch();
                      await refreshAll();
                      notify(`Restocked +5 for ${inv.sku}`);
                    }}
                  >
                    +5 Stock
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {tab === "orders" && (
        <section className="admin-section">
          <h2>Customer Orders & Dispatch</h2>
          <div className="admin-table">
            {(ordersQuery.data || []).map((ord) => (
              <div className="admin-row" key={ord.id}>
                <div>
                  <strong>{ord.order_number}</strong>
                  <small>
                    {ord.status.toUpperCase()} · {ord.payment_status.toUpperCase()} ·{" "}
                    {formatPrice(Number(ord.grand_total))}
                  </small>
                </div>
                <div className="admin-row-actions">
                  <select
                    value={ord.status}
                    onChange={async (e) => {
                      await updateAdminOrder(ord.order_number, { status: e.target.value });
                      await ordersQuery.refetch();
                      notify(`Updated ${ord.order_number} to ${e.target.value}.`);
                    }}
                  >
                    <option value="pending">pending</option>
                    <option value="confirmed">confirmed</option>
                    <option value="packed">packed</option>
                    <option value="shipped">shipped</option>
                    <option value="out_for_delivery">out_for_delivery</option>
                    <option value="delivered">delivered</option>
                    <option value="cancelled">cancelled</option>
                  </select>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {tab === "coupons" && (
        <section className="admin-section">
          <div className="admin-media-layout">
            <div>
              <h2>Active & Historical Coupons</h2>
              <div className="admin-table">
                {(couponsQuery.data || []).map((c) => (
                  <div className="admin-row" key={c.id}>
                    <div>
                      <strong>
                        {c.code} ({c.is_active ? "Active" : "Inactive"})
                      </strong>
                      <small>
                        {c.discount_type === "percent"
                          ? `${c.discount_value}% off`
                          : `₹${c.discount_value} flat`}{" "}
                        · Min ₹{c.minimum_order_value} · Used {c.usage_count}
                      </small>
                    </div>
                    {c.is_active && (
                      <div className="admin-row-actions">
                        <button
                          type="button"
                          onClick={async () => {
                            await deactivateAdminCoupon(c.id);
                            await couponsQuery.refetch();
                            notify(`Deactivated coupon ${c.code}`);
                          }}
                        >
                          Deactivate
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
            <aside className="admin-media-form">
              <h3>Create Coupon</h3>
              <form
                className="auth-form"
                onSubmit={async (e) => {
                  e.preventDefault();
                  try {
                    await createAdminCoupon({
                      code: couponCode,
                      discount_type: couponType,
                      discount_value: Number(couponValue),
                      minimum_order_value: Number(couponMin),
                      maximum_discount: couponMax ? Number(couponMax) : null,
                    });
                    setCouponCode("");
                    await couponsQuery.refetch();
                    notify(`Created coupon ${couponCode.toUpperCase()}`);
                  } catch (err) {
                    fail(err);
                  }
                }}
              >
                <label>
                  Code
                  <input
                    value={couponCode}
                    onChange={(e) => setCouponCode(e.target.value.toUpperCase())}
                    required
                  />
                </label>
                <label>
                  Type
                  <select
                    value={couponType}
                    onChange={(e) => setCouponType(e.target.value as "percent" | "flat")}
                  >
                    <option value="percent">Percentage</option>
                    <option value="flat">Flat INR</option>
                  </select>
                </label>
                <label>
                  Value
                  <input
                    type="number"
                    value={couponValue}
                    onChange={(e) => setCouponValue(e.target.value)}
                    required
                  />
                </label>
                <label>
                  Minimum Order (₹)
                  <input
                    type="number"
                    value={couponMin}
                    onChange={(e) => setCouponMin(e.target.value)}
                    required
                  />
                </label>
                <label>
                  Max Discount (₹)
                  <input
                    type="number"
                    value={couponMax}
                    onChange={(e) => setCouponMax(e.target.value)}
                  />
                </label>
                <button className="button dark full">Create Coupon</button>
              </form>
            </aside>
          </div>
        </section>
      )}

      {tab === "refunds" && (
        <section className="admin-section">
          <h2>Refund Requests</h2>
          <div className="admin-table">
            {(refundsQuery.data || []).map((r) => (
              <div className="admin-row" key={r.id}>
                <div>
                  <strong>
                    {formatPrice(Number(r.amount))} · {r.status.toUpperCase()}
                  </strong>
                  <small>{r.reason}</small>
                </div>
                <div className="admin-row-actions" style={{ display: "flex", gap: 8 }}>
                  {r.status === "requested" && (
                    <>
                      <button
                        type="button"
                        onClick={async () => {
                          await updateAdminRefund(r.id, "approved");
                          await refundsQuery.refetch();
                          notify("Refund approved.");
                        }}
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await updateAdminRefund(r.id, "rejected");
                          await refundsQuery.refetch();
                          notify("Refund rejected.");
                        }}
                      >
                        Reject
                      </button>
                    </>
                  )}
                  {(r.status === "requested" || r.status === "approved") && (
                    <button
                      type="button"
                      onClick={async () => {
                        await processAdminRefund(r.id);
                        await refundsQuery.refetch();
                        await refreshAll();
                        notify("Refund processed.");
                      }}
                    >
                      Process Refund
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
