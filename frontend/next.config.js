/** @type {import('next').NextConfig} */
const nextConfig = {
  experimental: {
    proxyTimeout: 120_000, // 2 min — Claude API calls can take 10-30s
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${process.env.BACKEND_URL || "http://localhost:8001"}/api/:path*`,
      },
    ];
  },
};

module.exports = nextConfig;
