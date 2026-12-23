import type { MetadataRoute } from "next";
export default function sitemap(): MetadataRoute.Sitemap {
  const base = process.env.NIRANTAR_APP_URL;
  if (!base) return [];
  return [
    "",
    "product",
    "workforce",
    "health",
    "intelligence",
    "subscriptions",
    "payments",
    "invoices",
    "checkout",
    "solutions",
    "security",
    "integrations",
    "pricing",
    "about",
    "contact",
    "api",
    "docs",
    "terms",
    "privacy",
    "demo",
  ].map((p) => ({ url: new URL("/welcome" + (p ? "/" + p : ""), base).href }));
}
