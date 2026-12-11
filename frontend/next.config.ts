import type { NextConfig } from "next";

/**
 * Browser calls same-origin `/api/*` so the session cookie is first-party.
 * `localhost` vs `127.0.0.1` against a direct API origin breaks SameSite=Lax cookies.
 * Server-only upstream (never expose secrets via NEXT_PUBLIC_*).
 */
const apiOrigin = (process.env.SUPPLYMIND_API_ORIGIN ?? "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);

const nextConfig: NextConfig = {
  reactStrictMode: true,
  /**
   * Next.js blocks dev-only resources (including the /_next/hmr upgrade) when the browser
   * reaches the dev server through a host it does not recognise. The dev server binds
   * `localhost`, but hitting `127.0.0.1` is the same machine under a different origin, so
   * the HMR socket was rejected and the client never hydrated. Allow it explicitly.
   */
  allowedDevOrigins: ["127.0.0.1"],
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${apiOrigin}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
