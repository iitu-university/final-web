import type { Metadata } from "next";
import { connection } from "next/server";
import { NavBar } from "@/components/NavBar";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Course Catalog", template: "%s · Course Catalog" },
  description: "Courses in web development, data, and design.",
};

export default async function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  await connection();
  return (
    <html lang="en">
      <body>
        <NavBar />
        {children}
      </body>
    </html>
  );
}
