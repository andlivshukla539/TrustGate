/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  transpilePackages: ['three'],
  experimental: {
    // `lib/types.ts` re-exports packages/shared-types, which sits outside apps/web.
    externalDir: true,
  },
};

module.exports = nextConfig;
