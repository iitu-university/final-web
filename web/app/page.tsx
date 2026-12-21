import { Suspense } from "react";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";
import { levelLabels, readCatalog, type Course } from "@/lib/courses";

async function readPopularCourses(): Promise<Course[]> {
  const response = await apiFetch("/courses?sort=popular&page_size=3", {
    signal: AbortSignal.timeout(4000),
  });
  return (await readCatalog(response)).courses;
}

export default function HomePage() {
  return (
    <Suspense
      fallback={
        <main className="mx-auto max-w-6xl px-6 py-12" role="status">
          Loading courses…
        </main>
      }
    >
      <HomeContent />
    </Suspense>
  );
}

async function HomeContent() {
  const courses = await readPopularCourses();

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
      <section
        className={`surface grid overflow-hidden ${courses.length ? "md:grid-cols-[1.2fr_1fr]" : ""}`}
      >
        <div className="self-center p-6 sm:p-9 lg:p-11">
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
            Web technology courses
          </h1>
          <p className="mt-3 max-w-md leading-7 text-[var(--muted-foreground)]">
            Browse courses in web development, databases, and design. Filter by
            level to find a course that fits.
          </p>
          <Link href="/courses" className={`${buttonVariants()} mt-6`}>
            Browse all courses
          </Link>
        </div>

        {courses.length === 0 && (
          <p className="px-6 pb-6 text-sm">
            The catalog is empty. Check back when courses have been published.
          </p>
        )}
        {courses.length > 0 && (
          <section
            aria-labelledby="popular-courses"
            className="min-w-0 border-t bg-[var(--background)] p-6 sm:p-9 md:border-t-0 md:border-l"
          >
            <h2
              id="popular-courses"
              className="mb-2 text-sm font-semibold text-[var(--muted-foreground)]"
            >
              Popular courses
            </h2>
            <ul className="divide-y">
              {courses.map(({ id, title, level, credits }) => (
                <li key={id}>
                  <Link
                    href={`/courses/${id}`}
                    className="group -mx-2 block rounded-lg px-2 py-3 transition-colors hover:bg-[var(--muted)]"
                  >
                    <span className="block break-words font-semibold group-hover:text-[var(--accent-text)]">
                      {title}
                    </span>
                    <span className="mt-0.5 block text-sm text-[var(--muted-foreground)]">
                      {levelLabels[level]} · {credits}{" "}
                      {credits === 1 ? "credit" : "credits"}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )}
      </section>

      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <Link
          href="/my-courses"
          className="surface group block p-5 transition-colors hover:border-brand sm:p-6"
        >
          <h2 className="text-lg font-semibold group-hover:text-[var(--accent-text)]">
            My courses
          </h2>
          <p className="mt-1 text-[var(--muted-foreground)]">
            View and manage your course enrollments.
          </p>
        </Link>
        <Link
          href="/about"
          className="surface group block p-5 transition-colors hover:border-brand sm:p-6"
        >
          <h2 className="text-lg font-semibold group-hover:text-[var(--accent-text)]">
            About the project
          </h2>
          <p className="mt-1 text-[var(--muted-foreground)]">
            Learn about the Advanced Web Technologies project.
          </p>
        </Link>
      </div>
    </main>
  );
}
