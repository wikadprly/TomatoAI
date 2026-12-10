import type { NextConfig } from "next";

// Netlify cukup menyajikan hasil export statis (tanpa fungsi server),
// sedangkan Docker tetap memakai output standalone.
const isStaticExport = process.env.NETLIFY === "true";

const nextConfig: NextConfig = {
  output: isStaticExport ? "export" : "standalone",
  poweredByHeader: false,
  ...(isStaticExport
    ? { images: { unoptimized: true } }
    : {
        async headers() {
          return [
            {
              source: "/:path*",
              headers: [
                { key: "X-Content-Type-Options", value: "nosniff" },
                {
                  key: "Referrer-Policy",
                  value: "strict-origin-when-cross-origin",
                },
                { key: "X-Frame-Options", value: "DENY" },
                {
                  key: "Permissions-Policy",
                  value: "camera=(self), microphone=(), geolocation=()",
                },
              ],
            },
            {
              // Bobot TF.js bersifat immutable: cache agresif agar model ~9,7 MB
              // tidak diunduh ulang pada setiap kunjungan.
              source: "/model/:path*",
              headers: [
                {
                  key: "Cache-Control",
                  value: "public, max-age=31536000, immutable",
                },
              ],
            },
          ];
        },
      }),
};

export default nextConfig;
