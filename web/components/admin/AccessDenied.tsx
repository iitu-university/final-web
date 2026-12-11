import Link from "next/link";

export function AccessDenied() {
  return (
    <main className="mx-auto max-w-2xl px-4 py-12">
      <h1 className="text-3xl font-bold">Insufficient permissions</h1>
      <p className="mt-3 text-[var(--muted-foreground)]">
        Only administrators can manage courses and lessons.
      </p>
      <Link
        href="/courses"
        className="mt-4 inline-block font-semibold underline"
      >
        Back to catalog
      </Link>
    </main>
  );
}
