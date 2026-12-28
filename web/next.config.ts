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

  // Phone testing with ONE tunnel: the web server forwards /api/... to the FastAPI server,
  // so the phone only ever talks to one address. Use it by setting
  // NEXT_PUBLIC_API_URL=/api in web/.env.local. Normal laptop work does not need it.
  // (Our API paths end in a slash, so Next must not strip trailing slashes.)
  skipTrailingSlashRedirect: true,
  // Lets `npm run dev` be opened through a tunnel address on a phone.
  allowedDevOrigins: ["*.trycloudflare.com", "*.ngrok-free.app"],
  async rewrites() {
    const target = process.env.API_PROXY_TARGET ?? "http://localhost:8000";
    return [
      // Paths that end in a slash (like /api/workers/) keep their slash...
      { source: "/api/:path*/", destination: `${target}/:path*/` },
      // ...and the rest (like /api/health) are forwarded as they are.
      { source: "/api/:path*", destination: `${target}/:path*` },
    ];
  },
};

export default nextConfig;
