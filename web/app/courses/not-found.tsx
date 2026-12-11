import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";

export default function CourseNotFound() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <h1 className="text-3xl font-bold">Course not found</h1>
      <Link href="/courses" className={`${buttonVariants()} mt-6`}>
        Back to catalog
      </Link>
    </main>
  );
}
