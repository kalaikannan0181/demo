export type CampaignOffer = {
  id: string;
  editLabel: string;
  title: string;
  description: string;
  detail: string;
  validity: string;
  highlights: string[];
  image?: string;
  video?: string;
  productId: string;
};

export type LookbookChapter = {
  title: string;
  note: string;
  image?: string;
  video?: string;
  productSlug: string;
};

export const offers: CampaignOffer[] = [
  {
    id: "wedding-edit",
    editLabel: "Bridal Trousseau Edit",
    title: "The Bridal Trousseau",
    description:
      "Handwoven 3-ply Kanjeevaram and kadwa Banarasi heirloom silks crafted for muhurtham vows and grand wedding pheras.",
    detail: "Use code VAEL10 · 10% off ₹15,000+",
    validity: "Complimentary custom blouse finishing & heirloom muslin storage wrap",
    highlights: ["Pure 3-ply mulberry silk", "Hand-beaten gold zari", "48-hr dispatch"],
    image: "/images/real-studio-rani.jpg",
    productId: "kanjeevaram-crimson-bridal",
  },
  {
    id: "trousseau-pairing",
    editLabel: "Festive Curation",
    title: "Trousseau Pairing",
    description:
      "Curate two or more heritage drapes across silk, zari, and tissue weaves to unlock tiered private-atelier savings.",
    detail: "Use code TROUSSEAU15 · 15% off ₹35,000+",
    validity: "Includes fall-pico finishing, tassels & Silk Mark authenticity certificate",
    highlights: ["Moss olive & antique gold", "Structured zari pallu", "Pre-drape option"],
    image: "/images/real-look-sage.jpg",
    productId: "olive-zari-kanjeevaram",
  },
  {
    id: "festive-brocade-soiree",
    editLabel: "Reception & Sangeet Edit",
    title: "Festive Brocade Soirée",
    description:
      "Rich jewel-toned brocade and contrast Paithani weaves tailored for evening receptions, sangeet nights, and milestone celebrations.",
    detail: "Use code WELCOME1000 · ₹1,000 off",
    validity: "Valid on first atelier order · Complimentary insured express delivery",
    highlights: ["Handloom Paithani motifs", "Unstitched silk blouse included", "Gift-boxed"],
    image: "/images/real-crimson-brocade-alt.jpg",
    productId: "paithani-saffron-magenta",
  },
];

export const lookbookChapters: LookbookChapter[] = [
  {
    title: "The Silk Archive",
    note: "Inside our New Delhi atelier rack — jewel-toned Banarasi and Kanjeevaram weaves.",
    image: "/images/real-lookbook-rack.jpg",
    productSlug: "kanchana-espresso-zari",
  },
  {
    title: "Amber Zardozi Study",
    note: "Hand-embroidered silk zardozi motifs framed against heirloom temple jewellery.",
    image: "/images/real-amber-zardozi-portrait.jpg",
    productSlug: "amber-gold-zardozi",
  },
];
