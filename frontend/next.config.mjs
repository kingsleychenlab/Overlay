/** @type {import('next').NextConfig} */
const API = process.env.OVERLAY_API_URL || "http://127.0.0.1:8000";

const nextConfig = {
  // Proxy API calls to the FastAPI backend so the browser stays same-origin.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API}/api/:path*` }];
  },
};

export default nextConfig;
