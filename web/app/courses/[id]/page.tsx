import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { buttonVariants } from "@/components/ui/button";
import { apiFetch, authorized } from "@/lib/api";
import { levelLabels, type CourseDetail } from "@/lib/courses";
import { getSession } from "@/lib/dal";
import { loginPath } from "@/lib/redirect";
import { GuestLikeButton, LikeButton } from "@/components/LikeButton";
import { CancelEnrollment, EnrollForm } from "@/components/EnrollForm";

async function readCourse(id: string) {
  if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(id) || id.length > 64) notFound();
  const session = await getSession();
  const response = await apiFetch(`/courses/${id}`, {
    headers: session ? authorized(session.token) : undefined,
  });
  if (response.status === 404) notFound();
  if (!response.ok) throw new Error("Could not load the course");
  return response.json() as Promise<CourseDetail>;
}

async function ownEnrollment(
  courseId: string,
  session: NonNullable<Awaited<ReturnType<typeof getSession>>>,
) {
  if (session.user.studentId === null) return undefined;
  const response = await apiFetch(
    `/students/${session.user.studentId}/enrollments`,
    { headers: authorized(session.token) },
  );
  if (response.status === 401) return undefined;
  if (!response.ok) throw new Error("Could not load the enrollment");
  const enrollments: { id: number; courseId: string }[] = await response.json();
  return enrollments.find((entry) => entry.courseId === courseId);
}

async function CourseActions({ course }: { course: CourseDetail }) {
  const { id } = course;
  const session = await getSession();
  const entry = session ? await ownEnrollment(id, session) : undefined;
  const login = loginPath(`/courses/${id}`);
  return (
    <section aria-labelledby="participation-heading" className="surface p-6">
      <h2
        id="participation-heading"
        className="text-xl font-semibold tracking-tight"
      >
        Join this course
      </h2>
      {entry ? (
        <p
          role="status"
          className="mt-3 rounded-lg bg-[var(--accent-soft)] px-3 py-2 text-sm font-medium text-[var(--accent-text)]"
        >
          <span aria-hidden="true">✓ </span>You are enrolled
        </p>
      ) : (
        <p className="mt-2 text-sm leading-6 text-[var(--muted-foreground)]">
          {session?.user.role === "admin"
            ? "Enter a student ID to enroll them."
            : session
              ? "Enroll to add this course to My courses."
              : "Log in to enroll or like this course."}
        </p>
      )}
      <div className="mt-4">
        {session ? (
          entry ? (
            <CancelEnrollment id={entry.id} courseId={id} onCoursePage />
          ) : (
            <EnrollForm courseId={id} isAdmin={session.user.role === "admin"} />
          )
        ) : (
          <Link href={login} className={`${buttonVariants()} gap-2`}>
            <span aria-hidden="true" className="text-lg leading-none">
              +
            </span>
            Enroll
          </Link>
        )}
      </div>
      <div className="mt-5 flex flex-wrap items-start justify-between gap-3 border-t pt-5">
        <p
          className="self-center text-sm text-[var(--muted-foreground)]"
          aria-live="polite"
        >
          <strong className="font-semibold text-[var(--foreground)]">
            {course.likes}
          </strong>{" "}
          {course.likes === 1 ? "like" : "likes"}
        </p>
        {session ? (
          <LikeButton courseId={id} liked={course.likedByMe} />
        ) : (
          <GuestLikeButton href={login} />
        )}
      </div>
    </section>
  );
}

function CourseDescription({ description }: { description: string }) {
  const paragraphs = description
    .trim()
    .split(/\r?\n(?:[ \t]*\r?\n)+/)
    .filter(Boolean);
  return (
    <section
      className="surface min-w-0 p-6 sm:p-8"
      aria-labelledby="overview-heading"
    >
      <h2
        id="overview-heading"
        className="text-2xl font-semibold tracking-tight"
      >
        Course overview
      </h2>
      {paragraphs.length ? (
        paragraphs.map((paragraph, index) => {
          const lines = paragraph.split(/\r?\n/);
          if (lines.every((line) => line.startsWith("- "))) {
            return (
              <div key={index} className="mt-6 border-t pt-6">
                <h3 className="text-lg font-semibold">What you’ll learn</h3>
                <ul className="mt-3 list-disc space-y-2 pl-5 leading-7 text-[var(--muted-foreground)] marker:text-[var(--accent-text)]">
                  {lines.map((line, item) => (
                    <li key={item} className="break-words">
                      {line.slice(2)}
                    </li>
                  ))}
                </ul>
              </div>
            );
          }
          return (
            <p
              key={index}
              className="mt-4 whitespace-pre-wrap break-words leading-7 text-[var(--muted-foreground)]"
            >
              {paragraph}
            </p>
          );
        })
      ) : (
        <p className="mt-4 text-[var(--muted-foreground)]">
          No description is available for this course.
        </p>
      )}
    </section>
  );
}

export default async function CoursePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const course = await readCourse(id);
  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
      <Link
        href="/courses"
        className="rounded text-sm font-semibold text-[var(--accent-text)] hover:underline"
      >
        All courses
      </Link>
      <header className="home-hero mt-4 rounded-3xl px-6 py-8 text-white sm:px-10 sm:py-10">
        <p className="text-sm font-semibold tracking-wide text-violet-200 uppercase">
          {course.isElective ? "Elective course" : "Required course"}
        </p>
        <h1 className="mt-3 max-w-3xl break-words text-3xl font-bold tracking-tight sm:text-5xl">
          {course.title}
        </h1>
        <dl className="mt-7 flex flex-wrap gap-x-8 gap-y-4 border-t border-white/20 pt-5 sm:gap-x-12">
          {[
            ["Level", levelLabels[course.level]],
            ["Credits", course.credits],
            ["Students enrolled", course.enrolledCount],
          ].map(([label, value]) => (
            <div key={label}>
              <dt className="text-sm text-violet-200">{label}</dt>
              <dd className="mt-1 font-semibold">{value}</dd>
            </div>
          ))}
        </dl>
      </header>
      <div className="mt-5 grid items-start gap-5 md:grid-cols-[minmax(0,1fr)_19rem]">
        <CourseDescription description={course.description} />
        <Suspense
          fallback={
            <p className="surface p-6 text-sm" role="status">
              Loading enrollment…
            </p>
          }
        >
          <CourseActions course={course} />
        </Suspense>
      </div>
    </main>
  );
}
