import type { NextConfig } from "next";

type RemotePattern = NonNullable<NonNullable<NextConfig["images"]>["remotePatterns"]>[number];

// Public R2 address for uploaded media (r2.dev or a custom domain), e.g. https://pub-xxxx.r2.dev.
function mediaPattern(): RemotePattern[] {
  const base = process.env.NEXT_PUBLIC_MEDIA_BASE_URL;
  if (!base) return [];
  const url = new URL(base);
  // Keep any path the base URL has (e.g. https://cdn.example.com/media); a bare host gives "".
  const basePath = url.pathname.replace(/\/+$/, "");
  return ["banners", "posts", "clans", "wars", "chronicles"].map((folder) => ({
    protocol: url.protocol === "http:" ? "http" : "https",
    hostname: url.hostname,
    pathname: `${basePath}/${folder}/**`,
  }));
}

const nextConfig: NextConfig = {
  redirects: async () => [
    // The clan directory's address before clans were real.
    { source: "/clan-wars", destination: "/clans", permanent: true },
  ],
  headers: async () => [
    {
      // The push service worker. A cached copy would keep an old one running.
      source: "/sw.js",
      headers: [
        { key: "Content-Type", value: "application/javascript; charset=utf-8" },
        { key: "Cache-Control", value: "no-cache, no-store, must-revalidate" },
      ],
    },
  ],
  images: {
    remotePatterns: [
      {
        protocol: "https",
        hostname: "images.unsplash.com",
      },
      // Only our own bucket (from NEXT_PUBLIC_MEDIA_BASE_URL). A "*.r2.dev" wildcard would let
      // anyone's public R2 bucket be fetched and cached through /_next/image.
      ...mediaPattern(),
    ],
  },
};

export default nextConfig;
