import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import {
  createAdminCategory,
  createAdminCollection,
  createAdminCoupon,
  deactivateAdminCoupon,
  deleteAdminCategory,
  deleteAdminCollection,
  fetchAdminCoupons,
  fetchAdminHomepageBlocks,
  fetchAdminInventory,
  fetchCategories,
  fetchCollections,
  fetchInventoryMovements,
  updateAdminCategory,
  updateAdminCollection,
  updateAdminInventory,
  upsertAdminHomepageBlock,
} from "../../api/admin";
import { formatPrice } from "../../data/catalog";

export function AdminCategoriesPage() {
  const queryClient = useQueryClient();
  const categoriesQuery = useQuery({ queryKey: ["categories"], queryFn: fetchCategories });
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [taxRate, setTaxRate] = useState("0.05");
  const [notice, setNotice] = useState("");

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["categories"] });

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Taxonomy & GST Rules
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Categories</h1>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-xs">{notice}</div>
      )}

      <div className="bg-white border border-[#D8D2C4] p-5 grid grid-cols-1 md:grid-cols-5 gap-3">
        <input
          placeholder="Category Name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          placeholder="slug (e.g. silk-dupatta)"
          value={slug}
          onChange={(e) => setSlug(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          placeholder="Description"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          type="number"
          step="0.01"
          placeholder="GST rate (0.05)"
          value={taxRate}
          onChange={(e) => setTaxRate(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <button
          type="button"
          onClick={async () => {
            if (!name.trim() || !slug.trim()) return;
            await createAdminCategory({
              name,
              slug: slug.toLowerCase().trim(),
              description,
              tax_rate: Number(taxRate),
              is_active: true,
            });
            setName("");
            setSlug("");
            setDescription("");
            setNotice("Category created.");
            refresh();
          }}
          className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase"
        >
          <Plus className="w-3.5 h-3.5 inline mr-1" /> Add Category
        </button>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-sm text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
              <th className="p-3">Name</th>
              <th className="p-3">Slug</th>
              <th className="p-3">Description</th>
              <th className="p-3">GST Rate</th>
              <th className="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {(categoriesQuery.data || []).map((c) => (
              <tr key={c.id}>
                <td className="p-3 font-medium">{c.name}</td>
                <td className="p-3 font-mono text-xs">{c.slug}</td>
                <td className="p-3 text-xs text-[#1E2A32]/75">{c.description || "—"}</td>
                <td className="p-3 text-xs">{(Number(c.tax_rate ?? 0.05) * 100).toFixed(1)}%</td>
                <td className="p-3 text-right space-x-2">
                  <button
                    type="button"
                    onClick={async () => {
                      const nextRate = Number(c.tax_rate ?? 0.05) === 0.05 ? 0.12 : 0.05;
                      await updateAdminCategory(c.id, {
                        name: c.name,
                        slug: c.slug,
                        description: c.description || "",
                        tax_rate: nextRate,
                        is_active: true,
                      });
                      setNotice(
                        `Updated GST rate on ${c.name} to ${(nextRate * 100).toFixed(0)}%.`,
                      );
                      refresh();
                    }}
                    className="px-2.5 py-1 border border-[#D8D2C4] text-xs"
                  >
                    Toggle GST (5% / 12%)
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await deleteAdminCategory(c.id);
                      setNotice(`Deactivated category ${c.name}.`);
                      refresh();
                    }}
                    className="px-2.5 py-1 border border-red-200 text-red-700 text-xs"
                  >
                    Deactivate
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminCollectionsPage() {
  const queryClient = useQueryClient();
  const collectionsQuery = useQuery({ queryKey: ["collections"], queryFn: fetchCollections });
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [kicker, setKicker] = useState("Curated Edit");
  const [description, setDescription] = useState("");
  const [imageUrl, setImageUrl] = useState("/images/real-collection-teal.jpg");
  const [notice, setNotice] = useState("");

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["collections"] });

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Editorial Curation
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Collections</h1>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-xs">{notice}</div>
      )}

      <div className="bg-white border border-[#D8D2C4] p-5 grid grid-cols-1 md:grid-cols-5 gap-3">
        <input
          placeholder="Collection Name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          placeholder="slug"
          value={slug}
          onChange={(e) => setSlug(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          placeholder="Kicker"
          value={kicker}
          onChange={(e) => setKicker(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          placeholder="Image URL"
          value={imageUrl}
          onChange={(e) => setImageUrl(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <button
          type="button"
          onClick={async () => {
            if (!name.trim() || !slug.trim()) return;
            await createAdminCollection({
              name,
              slug: slug.toLowerCase().trim(),
              kicker,
              description,
              image_url: imageUrl,
              is_active: true,
            });
            setName("");
            setSlug("");
            setDescription("");
            setNotice("Collection created.");
            refresh();
          }}
          className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase"
        >
          Add Collection
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {(collectionsQuery.data || []).map((col) => (
          <div key={col.id} className="bg-white border border-[#D8D2C4] p-4 flex flex-col gap-3">
            {col.image_url && (
              <img
                src={col.image_url}
                alt={col.name}
                className="w-full h-40 object-cover border border-[#D8D2C4]"
              />
            )}
            <div>
              <p className="text-[10px] uppercase tracking-wider text-[#8C6B38]">
                {col.kicker || "Collection"}
              </p>
              <h3 className="font-serif text-lg text-[#1E2A32]">{col.name}</h3>
              <p className="text-xs text-[#1E2A32]/65 font-mono">{col.slug}</p>
            </div>
            <div className="mt-auto flex gap-2">
              <button
                type="button"
                onClick={async () => {
                  await updateAdminCollection(col.id, {
                    name: col.name,
                    slug: col.slug,
                    kicker: col.kicker || "Featured Edit",
                    description: col.description || "",
                    image_url: col.image_url || undefined,
                    is_active: true,
                  });
                  setNotice(`Refreshed collection ${col.name}.`);
                  refresh();
                }}
                className="flex-1 py-1.5 border border-[#D8D2C4] text-xs"
              >
                Publish
              </button>
              <button
                type="button"
                onClick={async () => {
                  await deleteAdminCollection(col.id);
                  setNotice(`Deactivated ${col.name}.`);
                  refresh();
                }}
                className="px-2.5 py-1.5 border border-red-200 text-red-700 text-xs"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AdminInventoryPage() {
  const queryClient = useQueryClient();
  const inventoryQuery = useQuery({ queryKey: ["admin-inventory"], queryFn: fetchAdminInventory });
  const movementsQuery = useQuery({
    queryKey: ["admin-inventory-movements"],
    queryFn: fetchInventoryMovements,
  });

  const [onlyLow, setOnlyLow] = useState(false);
  const [search, setSearch] = useState("");
  const [draftQty, setDraftQty] = useState<Record<string, string>>({});
  const [draftReason, setDraftReason] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");

  const items = (inventoryQuery.data || []).filter((item) => {
    if (onlyLow && item.available_quantity > item.low_stock_threshold) return false;
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return item.sku.toLowerCase().includes(q) || item.product_name.toLowerCase().includes(q);
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#D8D2C4] pb-4">
        <div>
          <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
            Variant Stock Ledger
          </p>
          <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Inventory Management</h1>
        </div>
        <a
          href="/api/v1/admin/inventory/export"
          className="px-4 py-2 bg-[#1E2A32] text-white text-xs font-semibold uppercase tracking-wider flex items-center gap-2"
        >
          <Download className="w-3.5 h-3.5" /> Export CSV
        </a>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-xs">{notice}</div>
      )}

      <div className="bg-white border border-[#D8D2C4] p-4 flex flex-wrap items-center gap-4">
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search SKU or saree..."
          className="flex-1 min-w-[220px] px-3 py-2 bg-[#FAF8F4] border border-[#D8D2C4] text-sm"
        />
        <label className="flex items-center gap-2 text-xs font-medium">
          <input type="checkbox" checked={onlyLow} onChange={(e) => setOnlyLow(e.target.checked)} />
          Low-stock alerts only
        </label>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-sm text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
              <th className="p-3">SKU</th>
              <th className="p-3">Product</th>
              <th className="p-3">Variant</th>
              <th className="p-3">On Hand</th>
              <th className="p-3">Reserved</th>
              <th className="p-3">Available</th>
              <th className="p-3">Update Qty</th>
              <th className="p-3">Reason</th>
              <th className="p-3 text-right">Save</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {items.map((row) => (
              <tr key={row.variant_id}>
                <td className="p-3 font-mono text-xs">{row.sku}</td>
                <td className="p-3 font-medium">{row.product_name}</td>
                <td className="p-3 text-xs">
                  {row.size} · {row.colour}
                </td>
                <td className="p-3">{row.quantity}</td>
                <td className="p-3 text-amber-800">{row.reserved_quantity}</td>
                <td className="p-3 font-semibold">{row.available_quantity}</td>
                <td className="p-3">
                  <input
                    type="number"
                    min={row.reserved_quantity}
                    value={draftQty[row.variant_id] ?? String(row.quantity)}
                    onChange={(e) => setDraftQty({ ...draftQty, [row.variant_id]: e.target.value })}
                    className="w-20 px-2 py-1 border border-[#D8D2C4] text-xs"
                  />
                </td>
                <td className="p-3">
                  <input
                    value={draftReason[row.variant_id] ?? "restock"}
                    onChange={(e) =>
                      setDraftReason({ ...draftReason, [row.variant_id]: e.target.value })
                    }
                    className="w-32 px-2 py-1 border border-[#D8D2C4] text-xs"
                  />
                </td>
                <td className="p-3 text-right">
                  <button
                    type="button"
                    onClick={async () => {
                      const q = Number(draftQty[row.variant_id] ?? row.quantity);
                      await updateAdminInventory(
                        row.variant_id,
                        q,
                        draftReason[row.variant_id] || "restock",
                      );
                      setNotice(`Updated inventory for ${row.sku}.`);
                      queryClient.invalidateQueries({ queryKey: ["admin-inventory"] });
                      queryClient.invalidateQueries({ queryKey: ["admin-inventory-movements"] });
                    }}
                    className="px-3 py-1.5 bg-[#8C6B38] text-white text-xs"
                  >
                    Commit
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="bg-white border border-[#D8D2C4] p-5">
        <h2 className="font-serif text-xl text-[#1E2A32] mb-3">Stock Movement History</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left border-collapse">
            <thead>
              <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] uppercase">
                <th className="p-2.5">Variant ID</th>
                <th className="p-2.5">Delta</th>
                <th className="p-2.5">Reason</th>
                <th className="p-2.5">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#D8D2C4]">
              {(movementsQuery.data || []).slice(0, 20).map((m) => (
                <tr key={m.id}>
                  <td className="p-2.5 font-mono">{m.variant_id}</td>
                  <td
                    className={`p-2.5 font-semibold ${
                      m.change_amount >= 0 ? "text-emerald-700" : "text-red-700"
                    }`}
                  >
                    {m.change_amount >= 0 ? `+${m.change_amount}` : m.change_amount}
                  </td>
                  <td className="p-2.5">{m.reason}</td>
                  <td className="p-2.5">{new Date(m.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function AdminCouponsPage() {
  const queryClient = useQueryClient();
  const couponsQuery = useQuery({ queryKey: ["admin-coupons"], queryFn: fetchAdminCoupons });
  const [code, setCode] = useState("");
  const [discountType, setDiscountType] = useState<"percent" | "flat">("percent");
  const [discountValue, setDiscountValue] = useState("15");
  const [minOrder, setMinOrder] = useState("5000");
  const [maxDiscount, setMaxDiscount] = useState("4000");

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Promotions Engine
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Coupons & Discounts</h1>
      </div>

      <div className="bg-white border border-[#D8D2C4] p-5 grid grid-cols-1 md:grid-cols-6 gap-3">
        <input
          placeholder="CODE (e.g. SILK15)"
          value={code}
          onChange={(e) => setCode(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs uppercase"
        />
        <select
          value={discountType}
          onChange={(e) => setDiscountType(e.target.value as "percent" | "flat")}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        >
          <option value="percent">Percent (%)</option>
          <option value="flat">Flat (INR)</option>
        </select>
        <input
          type="number"
          placeholder="Value"
          value={discountValue}
          onChange={(e) => setDiscountValue(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          type="number"
          placeholder="Min Order"
          value={minOrder}
          onChange={(e) => setMinOrder(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <input
          type="number"
          placeholder="Max Cap"
          value={maxDiscount}
          onChange={(e) => setMaxDiscount(e.target.value)}
          className="px-3 py-2 border border-[#D8D2C4] text-xs"
        />
        <button
          type="button"
          onClick={async () => {
            if (!code.trim()) return;
            await createAdminCoupon({
              code: code.toUpperCase().trim(),
              discount_type: discountType,
              discount_value: Number(discountValue),
              minimum_order_value: Number(minOrder),
              maximum_discount: maxDiscount ? Number(maxDiscount) : null,
            });
            setCode("");
            queryClient.invalidateQueries({ queryKey: ["admin-coupons"] });
          }}
          className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase"
        >
          Create Coupon
        </button>
      </div>

      <div className="bg-white border border-[#D8D2C4] overflow-x-auto">
        <table className="w-full text-sm text-left border-collapse">
          <thead>
            <tr className="bg-[#FAF8F4] border-b border-[#D8D2C4] text-xs uppercase">
              <th className="p-3">Code</th>
              <th className="p-3">Offer</th>
              <th className="p-3">Min Order</th>
              <th className="p-3">Redemptions</th>
              <th className="p-3">Status</th>
              <th className="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#D8D2C4]">
            {(couponsQuery.data || []).map((c) => (
              <tr key={c.id}>
                <td className="p-3 font-mono font-semibold">{c.code}</td>
                <td className="p-3">
                  {c.discount_type === "percent"
                    ? `${c.discount_value}% off`
                    : `${formatPrice(Number(c.discount_value))} flat`}
                </td>
                <td className="p-3">{formatPrice(Number(c.minimum_order_value))}</td>
                <td className="p-3">
                  {c.usage_count} / {c.usage_limit ?? "∞"}
                </td>
                <td className="p-3">
                  <span
                    className={`px-2 py-0.5 text-xs ${
                      c.is_active ? "bg-emerald-50 text-emerald-700" : "bg-stone-100 text-stone-600"
                    }`}
                  >
                    {c.is_active ? "Active" : "Inactive"}
                  </span>
                </td>
                <td className="p-3 text-right">
                  {c.is_active && (
                    <button
                      type="button"
                      onClick={async () => {
                        await deactivateAdminCoupon(c.id);
                        queryClient.invalidateQueries({ queryKey: ["admin-coupons"] });
                      }}
                      className="px-3 py-1 border border-red-200 text-red-700 text-xs"
                    >
                      Deactivate
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminHomepagePage() {
  const queryClient = useQueryClient();
  const blocksQuery = useQuery({ queryKey: ["admin-homepage"], queryFn: fetchAdminHomepageBlocks });
  const [drafts, setDrafts] = useState<
    Record<
      string,
      {
        eyebrow: string;
        title: string;
        subtitle: string;
        cta_label: string;
        cta_url: string;
        media_url: string;
        media_type: "image" | "video";
        display_order: number;
        is_published: boolean;
      }
    >
  >({});
  const [notice, setNotice] = useState("");

  return (
    <div className="space-y-6">
      <div className="border-b border-[#D8D2C4] pb-4">
        <p className="text-[11px] uppercase tracking-[0.2em] text-[#8C6B38] font-semibold">
          Editorial CMS
        </p>
        <h1 className="font-serif text-3xl text-[#1E2A32] mt-1">Homepage Content Blocks</h1>
      </div>

      {notice && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-xs">{notice}</div>
      )}

      <div className="space-y-4">
        {(blocksQuery.data || []).map((block) => {
          const d = drafts[block.section_key] || {
            eyebrow: block.eyebrow || "",
            title: block.title,
            subtitle: block.subtitle || "",
            cta_label: block.cta_label || "",
            cta_url: block.cta_url || "",
            media_url: block.media_url || "",
            media_type: block.media_type,
            display_order: block.display_order,
            is_published: block.is_published,
          };
          return (
            <div key={block.id} className="bg-white border border-[#D8D2C4] p-5 space-y-3">
              <div className="flex items-center justify-between border-b border-[#D8D2C4] pb-2">
                <span className="font-mono text-xs font-semibold uppercase text-[#8C6B38]">
                  Section: {block.section_key}
                </span>
                <label className="flex items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={d.is_published}
                    onChange={(e) =>
                      setDrafts({
                        ...drafts,
                        [block.section_key]: { ...d, is_published: e.target.checked },
                      })
                    }
                  />
                  Published
                </label>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <input
                  value={d.eyebrow}
                  onChange={(e) =>
                    setDrafts({ ...drafts, [block.section_key]: { ...d, eyebrow: e.target.value } })
                  }
                  placeholder="Eyebrow"
                  className="px-3 py-2 border border-[#D8D2C4] text-xs"
                />
                <input
                  value={d.title}
                  onChange={(e) =>
                    setDrafts({ ...drafts, [block.section_key]: { ...d, title: e.target.value } })
                  }
                  placeholder="Headline"
                  className="px-3 py-2 border border-[#D8D2C4] text-xs"
                />
                <input
                  value={d.cta_label}
                  onChange={(e) =>
                    setDrafts({
                      ...drafts,
                      [block.section_key]: { ...d, cta_label: e.target.value },
                    })
                  }
                  placeholder="CTA Label"
                  className="px-3 py-2 border border-[#D8D2C4] text-xs"
                />
                <input
                  value={d.media_url}
                  onChange={(e) =>
                    setDrafts({
                      ...drafts,
                      [block.section_key]: { ...d, media_url: e.target.value },
                    })
                  }
                  placeholder="Media URL"
                  className="px-3 py-2 border border-[#D8D2C4] text-xs"
                />
              </div>

              <textarea
                rows={2}
                value={d.subtitle}
                onChange={(e) =>
                  setDrafts({ ...drafts, [block.section_key]: { ...d, subtitle: e.target.value } })
                }
                placeholder="Subtitle / Description"
                className="w-full px-3 py-2 border border-[#D8D2C4] text-xs"
              />

              <button
                type="button"
                onClick={async () => {
                  await upsertAdminHomepageBlock(block.section_key, {
                    section_key: block.section_key,
                    ...d,
                  });
                  setNotice(`Published updates for homepage block "${block.section_key}".`);
                  queryClient.invalidateQueries({ queryKey: ["admin-homepage"] });
                }}
                className="px-4 py-2 bg-[#8C6B38] text-white text-xs font-semibold uppercase"
              >
                Save Block
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
