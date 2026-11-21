"use client";

import { useEffect, type ReactNode } from "react";
import { AuthProvider } from "@/lib/auth";
import { syncNow } from "@/lib/offline";
import { ToastProvider } from "./ui";

export function Providers({ children }: { children: ReactNode }) {
  useEffect(() => {
    if ("serviceWorker" in navigator && process.env.NODE_ENV === "production") {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    const sync = () => syncNow();
    window.addEventListener("online", sync);
    const id = setInterval(sync, 60_000);
    return () => {
      window.removeEventListener("online", sync);
      clearInterval(id);
    };
  }, []);
  return (
    <AuthProvider>
      <ToastProvider>{children}</ToastProvider>
    </AuthProvider>
  );
}
