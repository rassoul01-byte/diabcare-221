import type { Metadata, Viewport } from "next";
// Polices embarquées dans le projet : la construction ne dépend pas d'un accès à Google Fonts
import "@fontsource-variable/plus-jakarta-sans";
import "@fontsource-variable/bricolage-grotesque";
import { Providers } from "@/components/providers";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "DiabCare 221 — Suivi du diabète", template: "%s · DiabCare 221" },
  description: "Plateforme sénégalaise de suivi du diabète : glycémie, traitements, alertes et lien direct avec votre soignant.",
  manifest: "/manifest.webmanifest",
  icons: { icon: "/icon.svg", apple: "/icon-192.png" },
  appleWebApp: { capable: true, title: "DiabCare", statusBarStyle: "default" },
};

export const viewport: Viewport = { themeColor: "#04785f", width: "device-width", initialScale: 1, viewportFit: "cover" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
