import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <h1 className="text-3xl font-bold">Page not found</h1>
      <Link href="/courses" className={`${buttonVariants()} mt-6`}>
        Browse courses
      </Link>
    </main>
  );
}
