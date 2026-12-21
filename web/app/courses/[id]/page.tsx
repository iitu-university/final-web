import { Pagination, pageNumber, pageSize } from "@/components/Pagination";
import { CourseCounters } from "@/components/CourseCounters";
import { FavoriteButton } from "@/components/FavoriteButton";
import { ProgressSummary } from "@/components/ProgressSummary";
import {
  formatDuration,
  type LessonSummary,
  type CourseProgress,
} from "@/lib/lessons";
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
    `/students/${session.user.studentId}/enrollments?course_id=${courseId}`,
    { headers: authorized(session.token) },
  );
  if (response.status === 401) return undefined;
  if (!response.ok) throw new Error("Could not load the enrollment");
  const enrollments: { id: number; courseId: string }[] = await response.json();
  return enrollments.find((entry) => entry.courseId === courseId);
}

async function CourseLearning({
  course,
  page,
  similarPage,
}: {
  course: CourseDetail;
  page: number;
  similarPage: number;
}) {
  const { id } = course;
  const session = await getSession();
  const admin = session?.user.role === "admin";
  const path = `/courses/${id}`;
  const login = loginPath(path);
  const [entry, listResponse, progressResponse, similarResponse] =
    await Promise.all([
      session ? ownEnrollment(id, session) : undefined,
      apiFetch(`${path}/lessons?page=${page}&page_size=${pageSize}`),
      session && !admin
        ? apiFetch(`${path}/progress`, { headers: authorized(session.token) })
        : undefined,
      apiFetch(`${path}/similar?limit=3&page=${similarPage}`),
    ]);
  if (
    !listResponse.ok ||
    (progressResponse && !progressResponse.ok) ||
    !similarResponse.ok
  )
    throw new Error("Could not load course details");
  const lessons: LessonSummary[] = await listResponse.json();
  const progress: CourseProgress | null = progressResponse
    ? await progressResponse.json()
    : null;
  const similar: { courseId: string; title: string }[] =
    await similarResponse.json();
  return (
    <div className="mt-5 grid items-start gap-5 md:grid-cols-[minmax(0,1fr)_20rem]">
      <aside className="surface min-w-0 space-y-5 p-5 md:col-start-2 md:row-start-1 sm:p-6">
        <h2 className="text-xl font-semibold">
          {entry
            ? "Your progress"
            : admin
              ? "Course management"
              : "Join this course"}
        </h2>
        {entry && progress ? (
          <>
            <ProgressSummary courseId={id} progress={progress} />
            <CancelEnrollment id={entry.id} courseId={id} onCoursePage />
          </>
        ) : (
          <>
            <p className="text-sm leading-6 text-[var(--muted-foreground)]">
              {admin
                ? "Enter a student ID to enroll them."
                : session
                  ? "Enroll to watch all lessons and track your progress."
                  : "Log in to preview lessons or enroll in this course."}
            </p>
            {session ? (
              <EnrollForm courseId={id} isAdmin={admin} />
            ) : (
              <Link href={login} className={buttonVariants()}>
                Enroll
              </Link>
            )}
          </>
        )}
        <div className="space-y-4 border-t pt-5">
          <CourseCounters
            key={id}
            id={id}
            signedIn={Boolean(session)}
            initial={{
              likes: course.likes,
              enrolledCount: course.enrolledCount,
            }}
          />
          <div className="flex flex-wrap gap-2">
            {session ? (
              <LikeButton courseId={id} liked={course.likedByMe} />
            ) : (
              <GuestLikeButton href={login} />
            )}
            {course.isFavorite !== null && (
              <FavoriteButton
                courseId={id}
                saved={course.isFavorite}
                from={path}
              />
            )}
          </div>
        </div>
      </aside>
      <div className="min-w-0 space-y-5 md:col-start-1 md:row-start-1">
        <section
          className="surface px-5 py-6 sm:px-8"
          aria-labelledby="lessons-heading"
        >
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2
              className="text-2xl font-semibold tracking-tight"
              id="lessons-heading"
            >
              Lessons
            </h2>
            <span className="text-sm tabular-nums text-[var(--muted-foreground)]">
              {listResponse.headers.get("X-Total-Count")} total ·{" "}
              {formatDuration(course.durationSeconds)}
            </span>
          </div>
          {lessons.length === 0 && (
            <p className="text-sm text-[var(--muted-foreground)]">
              No published lessons yet. Check back later.
            </p>
          )}
          <ol className="divide-y">
            {lessons.map((lesson, index) => {
              const done = progress?.completedLessonIds.includes(lesson.id);
              const locked =
                !session || (!admin && !entry && !lesson.isPreview);
              const href = `${path}/lessons/${lesson.id}`;
              return (
                <li key={lesson.id}>
                  <Link
                    href={session ? href : loginPath(href)}
                    className="group flex items-center gap-3 rounded-lg py-4 text-sm"
                  >
                    <span
                      className="grid size-9 shrink-0 place-items-center rounded-full bg-[var(--accent-soft)] font-semibold text-[var(--accent-text)]"
                      aria-hidden
                    >
                      {done
                        ? "✓"
                        : String((page - 1) * pageSize + index + 1).padStart(
                            2,
                            "0",
                          )}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block font-semibold group-hover:text-[var(--accent-text)]">
                        {lesson.title}
                      </span>
                      {done ? (
                        <span className="text-xs text-[var(--accent-text)]">
                          Completed
                        </span>
                      ) : (
                        lesson.isPreview && (
                          <span className="text-xs text-[var(--accent-text)]">
                            Preview
                          </span>
                        )
                      )}
                    </span>
                    {locked && (
                      <svg
                        role="img"
                        aria-label="Locked"
                        className="size-4 shrink-0"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth={1.8}
                      >
                        <rect x="5" y="10" width="14" height="11" rx="2" />
                        <path d="M8 10V7a4 4 0 0 1 8 0v3" />
                      </svg>
                    )}
                    <span className="shrink-0 tabular-nums text-[var(--muted-foreground)]">
                      {formatDuration(lesson.durationSeconds)}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ol>
          <Pagination
            label="Lesson pages"
            path={path}
            page={page}
            total={Number(listResponse.headers.get("X-Total-Count"))}
            keep={
              similarPage > 1 ? { similar: String(similarPage) } : undefined
            }
            anchor="#lessons-heading"
          />
        </section>
        <CourseDescription description={course.description} />
        <section className="surface p-6 sm:p-8">
          <h2 id="similar" className="mb-3 text-xl font-semibold">
            Similar courses
          </h2>
          {similar.length ? (
            <ul className="divide-y">
              {similar.map((item) => (
                <li key={item.courseId}>
                  <Link
                    href={`/courses/${item.courseId}`}
                    className="text-link flex justify-between gap-3 py-3"
                  >
                    {item.title} <span aria-hidden>↗</span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm">
              No similar courses yet.{" "}
              <Link className="text-link" href="/courses">
                Browse the catalog
              </Link>
            </p>
          )}
          <Pagination
            label="Similar course pages"
            path={path}
            page={similarPage}
            size={3}
            param="similar"
            total={Number(similarResponse.headers.get("X-Total-Count"))}
            keep={page > 1 ? { page: String(page) } : undefined}
            anchor="#similar"
          />
        </section>
      </div>
    </div>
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
  searchParams,
}: {
  searchParams: Promise<{ page?: string; similar?: string }>;
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const query = await searchParams;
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
            ["Lessons", course.lessonCount],
          ].map(([label, value]) => (
            <div key={label}>
              <dt className="text-sm text-violet-200">{label}</dt>
              <dd className="mt-1 font-semibold">{value}</dd>
            </div>
          ))}
        </dl>
      </header>
      <Suspense
        fallback={
          <p role="status" className="surface mt-5 p-6">
            Loading lessons…
          </p>
        }
      >
        <CourseLearning
          course={course}
          page={pageNumber(query.page)}
          similarPage={pageNumber(query.similar)}
        />
      </Suspense>
    </main>
  );
}
