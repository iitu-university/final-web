"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const links = [
  { href: "/", label: "Home" },
  { href: "/courses", label: "Courses" },
  { href: "/my-courses", label: "My courses" },
  { href: "/favorites", label: "Favorites" },
  { href: "/assistant", label: "Assistant" },
  { href: "/about", label: "About" },
  { href: "/account", label: "Account" },
];

export function NavBar() {
  const pathname = usePathname();
  return (
    <nav aria-label="Main navigation" className="border-b bg-[var(--card)]">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 sm:px-6">
        <Link
          href="/"
          className="flex items-center gap-2.5 rounded-lg font-bold tracking-tight"
        >
          <span
            aria-hidden="true"
            className="grid size-8 place-items-center rounded-lg bg-brand font-mono text-xs text-white"
          >
            &lt;/&gt;
          </span>
          Course Catalog
        </Link>
        <div className="flex flex-wrap items-center gap-1">
          {links.map(({ href, label }) => {
            const active = pathname === href || pathname.startsWith(`${href}/`);
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "rounded-lg px-3 py-2 text-sm font-medium text-[var(--muted-foreground)] transition-colors hover:bg-[var(--muted)] hover:text-[var(--foreground)]",
                  active &&
                    "bg-[var(--accent-soft)] font-semibold text-[var(--accent-text)]",
                )}
              >
                {label}
              </Link>
            );
          })}
        </div>
      </div>
    </nav>
  );
}
