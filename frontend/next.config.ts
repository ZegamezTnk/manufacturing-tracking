import type { NextConfig } from "next";

// The browser only talks to Next.js; /api/* is proxied to Django, so there is
// no CORS setup and the backend URL is decided at build time.
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // Django URLs end with a slash; keep it instead of redirecting it away.
  skipTrailingSlashRedirect: true,
  async rewrites() {
    return [
      { source: "/api/:path*/", destination: `${backendUrl}/api/:path*/` },
    ];
  },
};

export default nextConfig;
