import type { NextConfig } from "next";

const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  allowedDevOrigins: ["192.168.*.*", "10.*.*.*"],
  experimental: { proxyClientMaxBodySize: "50mb" },
  rewrites: async () => [{ source: "/api/:path*", destination: `${apiUrl}/:path*` }],
};

export default config;
