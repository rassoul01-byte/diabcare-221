/** @type {import('next').NextConfig} */
const API = process.env.API_URL || "http://127.0.0.1:8000";
// Sur Vercel, l'adresse de l'API (Render) est obligatoire : sans elle, toutes les requêtes échoueraient
if ((process.env.VERCEL || process.env.HOSTINGER) && !process.env.API_URL) {
  throw new Error("Variable API_URL manquante : renseignez l'adresse de l'API Render dans les variables d'environnement de l'hébergeur (Vercel ou Hostinger).");
}
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // « standalone » seulement pour l'image Docker ; Vercel et Hostinger lancent « next start »
  ...(process.env.NEXT_STANDALONE === "1" ? { output: "standalone" } : {}),
  async rewrites() {
    // même origine pour le navigateur : le cookie httpOnly de rafraîchissement fonctionne sans CORS
    return [{ source: "/api/:path*", destination: `${API}/api/:path*` }];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
      { source: "/sw.js", headers: [{ key: "Cache-Control", value: "no-cache" }, { key: "Service-Worker-Allowed", value: "/" }] },
    ];
  },
};
export default nextConfig;
