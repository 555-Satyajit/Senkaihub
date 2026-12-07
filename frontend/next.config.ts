import type { NextConfig } from "next";

type RemotePattern = NonNullable<NonNullable<NextConfig["images"]>["remotePatterns"]>[number];

// Public R2 address for uploaded media (r2.dev or a custom domain), e.g. https://pub-xxxx.r2.dev.
function mediaPattern(): RemotePattern[] {
  const base = process.env.NEXT_PUBLIC_MEDIA_BASE_URL;
  if (!base) return [];
  const url = new URL(base);
  return [{ protocol: url.protocol === "http:" ? "http" : "https", hostname: url.hostname, pathname: "/banners/**" }];
}

const nextConfig: NextConfig = {
  images: {
    remotePatterns: [
      {
        protocol: "https",
        hostname: "images.unsplash.com",
      },
      ...mediaPattern(),
    ],
  },
};

export default nextConfig;
