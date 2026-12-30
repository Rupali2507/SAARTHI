import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },

  // Browser requests use /api and the web server forwards them to FastAPI.
  // This keeps the session cookie on the same origin for laptop and phone testing.
  // (Our API paths end in a slash, so Next must not strip trailing slashes.)
  skipTrailingSlashRedirect: true,
  // Lets `npm run dev` be opened through a tunnel address on a phone.
  allowedDevOrigins: ["*.trycloudflare.com", "*.ngrok-free.app", "*.ngrok-free.dev"],
  async rewrites() {
    const target = process.env.API_PROXY_TARGET ?? "http://127.0.0.1:8000";
    return [
      // Paths that end in a slash (like /api/workers/) keep their slash...
      { source: "/api/:path*/", destination: `${target}/:path*/` },
      // ...and the rest (like /api/health) are forwarded as they are.
      { source: "/api/:path*", destination: `${target}/:path*` },
    ];
  },
};

export default nextConfig;
