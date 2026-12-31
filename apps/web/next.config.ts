import type { NextConfig } from "next";

const apiUrl = (process.env.API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

const config: NextConfig = {
  agentRules: false,
  distDir: process.env.DIST_DIR ?? ".next",
  allowedDevOrigins: ["192.168.*.*", "10.*.*.*"],
  experimental: { agentUpgrade: false, proxyClientMaxBodySize: "50mb" },
  images: {
    remotePatterns: [{ protocol: "https", hostname: "*.s3.*.amazonaws.com", pathname: "/photos/**" }],
  },
  rewrites: async () => [{ source: "/api/:path*", destination: `${apiUrl}/:path*` }],
};

export default config;
