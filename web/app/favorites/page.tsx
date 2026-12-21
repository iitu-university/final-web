import { Pagination, pageNumber, pageSize } from "@/components/Pagination";
import Link from "next/link";
import { FavoriteButton } from "@/components/FavoriteButton";
import { buttonVariants } from "@/components/ui/button";
import { verifySession } from "@/lib/dal";
import { apiFetch, authorized } from "@/lib/api";
import { levelLabels, type Course } from "@/lib/courses";

export default async function FavoritesPage({
  searchParams,
}: {
  searchParams: Promise<{ page?: string }>;
}) {
  const page = pageNumber((await searchParams).page);
  const { user, token } = await verifySession("/favorites");
  if (user.role !== "student")
    return (
      <main className="mx-auto max-w-3xl p-8">
        <h1 className="text-3xl font-bold">Insufficient permissions</h1>
        <p className="mt-3">
          Favorites are available to students.{" "}
          <Link className="text-link" href="/admin/courses">
            Manage courses
          </Link>
        </p>
      </main>
    );
  const response = await apiFetch(
    `/favorites?page=${page}&page_size=${pageSize}`,
    { headers: authorized(token) },
  );
  if (!response.ok) throw new Error("Could not load favorites");
  const courses: Pick<Course, "id" | "title" | "level" | "credits">[] =
    await response.json();
  return (
    <main className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Favorites</h1>
      {courses.length === 0 ? (
        <section className="surface mt-6 p-6">
          <p>Save a course with the bookmark button to find it here.</p>
          <Link
            className={buttonVariants({ className: "mt-4" })}
            href="/courses"
          >
            Browse courses
          </Link>
        </section>
      ) : (
        <ul className="surface mt-6 divide-y px-5">
          {courses.map((course) => (
            <li
              key={course.id}
              className="flex items-center justify-between gap-4 py-5"
            >
              <div>
                <Link className="text-link" href={`/courses/${course.id}`}>
                  {course.title}
                </Link>
                <p className="mt-1 text-sm text-[var(--muted-foreground)]">
                  {levelLabels[course.level]} · Credits {course.credits}
                </p>
              </div>
              <FavoriteButton
                saved
                compact
                courseId={course.id}
                from="/favorites"
              />
            </li>
          ))}
        </ul>
      )}
      <Pagination
        path="/favorites"
        label="Favorites pages"
        total={Number(response.headers.get("X-Total-Count"))}
        page={page}
      />
    </main>
  );
}
