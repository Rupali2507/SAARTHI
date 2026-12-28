import type { MetadataRoute } from "next";

// Makes the web app installable ("Add to Home screen"). No offline caching in the prototype.
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "SAARTHI field task copilot",
    short_name: "SAARTHI",
    description: "Guides field workers through a task checklist.",
    start_url: "/",
    display: "standalone",
    background_color: "#191919",
    theme_color: "#191919",
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
