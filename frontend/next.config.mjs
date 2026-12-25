// The address is built into the website, so on Vercel a change needs a new deployment.
const backend = process.env.BACKEND_URL || (process.env.VERCEL ? undefined : "http://127.0.0.1:8000");
if (!backend?.startsWith("http")) {
  throw new Error("Set BACKEND_URL in the project's Environment Variables on Vercel, such as https://my-app.duckdns.org");
}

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
