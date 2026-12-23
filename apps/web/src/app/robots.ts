import type { MetadataRoute } from "next";
export default function robots(): MetadataRoute.Robots {
  const base = process.env.NIRANTAR_APP_URL;
  return {
    rules: { userAgent: "*", allow: ["/welcome", "/_next/static/"], disallow: "/" },
    sitemap: base ? new URL("/sitemap.xml", base).href : undefined,
  };
}
