const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

/** @type {import('next').NextConfig} */
const nextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // The dashboard waits for the sign-in check, so Next.js can't measure how fast its pages open.
  experimental: { instantInsights: { validationLevel: "manual-warning" } },
  // The browser only talks to Next.js, so there is no CORS and the login cookie works.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
