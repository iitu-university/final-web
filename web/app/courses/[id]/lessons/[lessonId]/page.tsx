import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { LessonPlayer } from "@/components/LessonPlayer";
import { EnrollForm } from "@/components/EnrollForm";
import { apiFetch, authorized } from "@/lib/api";
import { verifySession } from "@/lib/dal";
import {
  formatDuration,
  type CourseProgress,
  type LessonSummary,
} from "@/lib/lessons";
import { loginPath } from "@/lib/redirect";

export default async function LessonPage({
  params,
}: {
  params: Promise<{ id: string; lessonId: string }>;
}) {
  const { id, lessonId } = await params;
  if (
    !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(id) ||
    id.length > 64 ||
    !/^[1-9]\d*$/.test(lessonId)
  )
    notFound();
  const path = `/courses/${id}`;
  const href = `${path}/lessons/${lessonId}`;
  const session = await verifySession(href);
  const headers = authorized(session.token);
  const [outline, details, progressResponse] = await Promise.all([
    apiFetch(`${path}/lessons?around_id=${lessonId}&page_size=3`),
    apiFetch(`/lessons/${lessonId}`, { headers }),
    apiFetch(`${path}/progress`, { headers }),
  ]);
  if (details.status === 401 || progressResponse.status === 401)
    redirect(loginPath(href, true));
  if (outline.status === 404 || details.status === 404) notFound();
  if (!outline.ok || !progressResponse.ok)
    throw new Error("Lesson unavailable");
  const lessons: LessonSummary[] = await outline.json();
  const index = lessons.findIndex((item) => String(item.id) === lessonId);
  if (index < 0) notFound();
  const back = (
    <Link className="text-link text-sm" href={path}>
      ← Back to course
    </Link>
  );
  if (details.status === 403)
    return (
      <main className="mx-auto max-w-xl px-4 py-12">
        {back}
        <section className="surface mt-5 space-y-4 p-6">
          <h1 className="text-2xl font-bold">Enrollment required</h1>
          <p>
            Enroll in this course to watch “{lessons[index].title}” and save
            your progress.
          </p>
          <EnrollForm courseId={id} isAdmin={false} />
        </section>
      </main>
    );
  if (!details.ok) throw new Error("Lesson unavailable");
  const lesson: LessonSummary & { description: string } = await details.json();
  const progress: CourseProgress = await progressResponse.json();
  const canMark = session.user.role === "student" && progress.totalLessons > 0;
  const prev = lessons[index - 1];
  const next = lessons[index + 1];
  return (
    <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6 sm:py-12">
      {back}
      <section className="surface mt-5 p-4 sm:p-8">
        <p className="eyebrow">
          Lesson {Number(outline.headers.get("X-Page-Offset")) + index + 1} of{" "}
          {outline.headers.get("X-Total-Count")} ·{" "}
          {formatDuration(lesson.durationSeconds)}
          {lesson.isPreview ? " · Preview" : ""}
        </p>
        <h1 className="my-4 text-2xl font-bold tracking-tight sm:text-3xl">
          {lesson.title}
        </h1>
        <LessonPlayer
          key={lesson.id}
          courseId={id}
          lessonId={lesson.id}
          title={lesson.title}
          completed={
            canMark ? progress.completedLessonIds.includes(lesson.id) : null
          }
        />
        <p className="mt-5 whitespace-pre-wrap leading-7 text-[var(--muted-foreground)]">
          {lesson.description || "No description for this lesson."}
        </p>
        {!canMark && session.user.role === "student" && (
          <div className="mt-5 space-y-3 border-t pt-5">
            <p>Enroll to save your progress and watch the full course.</p>
            <EnrollForm courseId={id} isAdmin={false} />
          </div>
        )}
        <nav
          aria-label="Lesson navigation"
          className="mt-6 grid grid-cols-2 gap-4 border-t pt-5 text-sm"
        >
          {prev && (
            <Link className="text-link" href={`${path}/lessons/${prev.id}`}>
              ← Previous lesson
              <span className="mt-1 block font-normal text-[var(--muted-foreground)]">
                {prev.title}
              </span>
            </Link>
          )}
          {next ? (
            <Link
              className="text-link col-start-2 text-right"
              href={`${path}/lessons/${next.id}`}
            >
              Next lesson →
              <span className="mt-1 block font-normal text-[var(--muted-foreground)]">
                {next.title}
              </span>
            </Link>
          ) : (
            <Link className="text-link col-start-2 text-right" href={path}>
              Course overview →
            </Link>
          )}
        </nav>
      </section>
    </main>
  );
}
