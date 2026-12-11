import { Catalog } from "@/components/Catalog";
import { apiFetch, authorized } from "@/lib/api";
import { catalogPageSize, readCatalog } from "@/lib/courses";
import { getSession } from "@/lib/dal";

export default async function CoursesPage() {
  const session = await getSession();
  const initial = await readCatalog(
    await apiFetch(`/courses?page_size=${catalogPageSize}`, {
      headers: session ? authorized(session.token) : undefined,
    }),
  );
  return (
    <main className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <div className="surface mb-6 px-6 py-8 sm:px-8">
        <p className="eyebrow mb-3">Course catalog</p>
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
          Choose a course that moves you forward.
        </h1>
        <p className="mt-3 text-[var(--muted-foreground)]">
          Explore practical courses for every stage of your web development
          journey.
        </p>
      </div>
      <Catalog initial={initial} signedIn={Boolean(session)} />
    </main>
  );
}
