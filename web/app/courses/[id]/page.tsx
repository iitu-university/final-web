import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { buttonVariants } from "@/components/ui/button";
import { apiFetch, authorized } from "@/lib/api";
import { levelLabels, type Course } from "@/lib/courses";
import { getSession } from "@/lib/dal";
import { loginPath } from "@/lib/redirect";
import { LikeButton } from "@/components/LikeButton";
import { CancelEnrollment, EnrollForm } from "@/components/EnrollForm";

async function readCourse(id: string) {
  if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(id) || id.length > 64) notFound();
  const response = await apiFetch(`/courses/${id}`);
  if (response.status === 404) notFound();
  if (!response.ok) throw new Error("Не удалось загрузить курс");
  return response.json() as Promise<Course>;
}

async function ownEnrollment(courseId: string, session: NonNullable<Awaited<ReturnType<typeof getSession>>>) {
  if (session.user.studentId === null) return undefined;
  const response = await apiFetch(`/students/${session.user.studentId}/enrollments`, { headers: authorized(session.token) });
  if (response.status === 401) return undefined;
  if (!response.ok) throw new Error("Не удалось загрузить запись на курс");
  const enrollments: { id: number; courseId: string }[] = await response.json();
  return enrollments.find((entry) => entry.courseId === courseId);
}

async function CourseActions({ course }: { course: Course }) {
  const { id } = course;
  const session = await getSession();
  const entry = session ? await ownEnrollment(id, session) : undefined;
  const login = loginPath(`/courses/${id}`);
  return (
    <section aria-label="Запись на курс" className="mt-8 rounded-xl border bg-[var(--card)] p-5">
      <p className="font-semibold" aria-live="polite">Записано {course.enrolledCount} · Лайки {course.likes}</p>
      {entry && <p role="status" className="mt-2 text-sm">Вы записаны на курс.</p>}
      <div className="mt-5 flex flex-wrap items-start gap-3">
        {session ? (
          <>
            {entry ? <CancelEnrollment id={entry.id} courseId={id} onCoursePage /> :
              <EnrollForm courseId={id} isAdmin={session.user.role === "admin"} />}
            <LikeButton courseId={id} />
          </>
        ) : (
          <>
            <Link href={login} className={buttonVariants()}>Записаться</Link>
            <Link href={login} className={buttonVariants({ variant: "outline" })}>Лайк</Link>
          </>
        )}
      </div>
    </section>
  );
}

export default async function CoursePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const course = await readCourse(id);
  return (
    <main className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <Link href="/courses" className="rounded text-sm font-semibold underline">Все курсы</Link>
      <p className="mt-6 text-sm font-medium text-[var(--muted-foreground)]">
        {levelLabels[course.level]} · {course.isElective ? "Факультатив" : "Обязательный курс"} · Кредиты {course.credits}
      </p>
      <h1 className="mt-3 break-words text-3xl font-bold tracking-tight sm:text-5xl">{course.title}</h1>
      <p className="mt-6 whitespace-pre-wrap break-words text-lg leading-8 text-[var(--muted-foreground)]">{course.description}</p>
      <Suspense fallback={<p className="mt-8" role="status">Загружаем данные записи…</p>}>
        <CourseActions course={course} />
      </Suspense>
    </main>
  );
}
