import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";

export default function HomePage() {
  return (
    <main className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
      <div className="max-w-2xl">
        <h1 className="text-4xl font-bold tracking-tight sm:text-6xl">Курсы по веб-технологиям</h1>
        <p className="mt-6 text-lg leading-8 text-[var(--muted-foreground)]">
          Найдите курс по своему уровню, запишитесь и управляйте записями в личном кабинете.
        </p>
        <Link href="/courses" className={`${buttonVariants({ size: "lg" })} mt-8`}>Открыть каталог</Link>
      </div>
    </main>
  );
}
