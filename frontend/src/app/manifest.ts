import type { MetadataRoute } from "next";

// The --background token. A manifest can't read CSS variables.
const BACKGROUND = "#18191e";

/** Lets people install the site. On iPhone and iPad, notifications only work once they have. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/",
    name: "SenkaiHub",
    short_name: "SenkaiHub",
    description: "Join clans, unlock progress-gated spoiler vaults, and compete in Clan Wars.",
    start_url: "/feed",
    scope: "/",
    display: "standalone",
    background_color: BACKGROUND,
    theme_color: BACKGROUND,
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
      {
        src: "/icons/icon-maskable-512.png",
        sizes: "512x512",
        type: "image/png",
        purpose: "maskable",
      },
    ],
  };
}
