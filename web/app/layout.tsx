import type { Metadata } from "next";
import { connection } from "next/server";
import { NavBar } from "@/components/NavBar";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Каталог курсов", template: "%s · Каталог курсов" },
  description: "Учебные курсы по веб-разработке, данным и дизайну.",
};

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  await connection();
  return <html lang="ru"><body><NavBar />{children}</body></html>;
}
