import { Catalog } from "@/components/Catalog";
import { apiFetch } from "@/lib/api";
import { catalogPageSize, readCatalog } from "@/lib/courses";

export default async function CoursesPage() {
  const initial = await readCatalog(await apiFetch(`/courses?page_size=${catalogPageSize}`));
  return (
    <main className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
      <h1 className="mb-7 text-3xl font-bold tracking-tight sm:text-4xl">All courses</h1>
      <Catalog initial={initial} />
    </main>
  );
}
