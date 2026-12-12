export const VAEL_IMAGE_FALLBACK =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 800">' +
      '<rect width="600" height="800" fill="#FAF8F4"/>' +
      '<rect x="28" y="28" width="544" height="744" fill="none" stroke="#D8D2C4" stroke-width="2"/>' +
      '<text x="300" y="382" text-anchor="middle" font-family="Georgia,serif" font-size="44" letter-spacing="8" fill="#1E2A32">VAEL</text>' +
      '<text x="300" y="422" text-anchor="middle" font-family="sans-serif" font-size="13" letter-spacing="4" fill="#8C6B38">SAREE ATELIER</text>' +
      "</svg>",
  );

export function handleImageError(event: React.SyntheticEvent<HTMLImageElement>) {
  const img = event.currentTarget;
  if (img.dataset.fallbackApplied === "1") return;
  console.warn("[VAEL media] Image failed to load:", img.currentSrc || img.src);
  img.dataset.fallbackApplied = "1";
  img.src = VAEL_IMAGE_FALLBACK;
}
