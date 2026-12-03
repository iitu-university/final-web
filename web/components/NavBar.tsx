"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const links = [
  { href: "/courses", label: "Курсы" },
  { href: "/my-courses", label: "Мои курсы" },
  { href: "/about", label: "О проекте" },
  { href: "/account", label: "Аккаунт" },
];

export function NavBar() {
  const pathname = usePathname();
  return (
    <nav aria-label="Основная навигация" className="border-b border-slate-800 bg-slate-950 text-slate-100">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3 sm:px-6">
        <Link href="/" className="mr-2 rounded font-bold tracking-tight text-white">Каталог курсов</Link>
        {links.map(({ href, label }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <Link key={href} href={href} aria-current={active ? "page" : undefined}
              className={cn("rounded-md px-2 py-2 text-sm transition-colors hover:bg-slate-800 hover:text-blue-200", active && "bg-slate-800 text-blue-200")}>
              {label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
