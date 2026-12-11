import Link from "next/link";
import { CancelEnrollment } from "@/components/EnrollForm";
import { buttonVariants } from "@/components/ui/button";
import { gql } from "@/lib/graphql";
import { verifySession } from "@/lib/dal";
import { levelLabels, type Level } from "@/lib/courses";

const MY_COURSES = `
  query MyCourses($id: ID!) {
    student(id: $id) {
      enrollments { id enrolledAt course { id title credits level } }
    }
  }
`;

type MyCourses = {
  student: {
    enrollments: {
      id: string;
      enrolledAt: string;
      course: { id: string; title: string; credits: number; level: Level };
    }[];
  } | null;
};

const formatDate = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeZone: "Asia/Almaty",
});

export default async function MyCoursesPage() {
  const { user, token } = await verifySession("/my-courses");
  const result =
    user.studentId === null
      ? null
      : await gql<MyCourses>(MY_COURSES, { id: String(user.studentId) }, token);
  const entries = result?.student?.enrollments ?? [];
  return (
    <main className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">My courses</h1>
      {user.role === "admin" ? (
        <p className="mt-6">
          Student enrollments are available in your{" "}
          <Link className="underline" href="/account">
            account
          </Link>
          .
        </p>
      ) : entries.length === 0 ? (
        <div className="mt-6 surface p-5">
          <p>You have not enrolled in any courses yet.</p>
          <Link href="/courses" className={`${buttonVariants()} mt-4`}>
            Browse courses
          </Link>
        </div>
      ) : (
        <ul className="mt-6 grid gap-3">
          {entries.map(({ id, course, enrolledAt }) => (
            <li
              key={id}
              className="flex flex-wrap items-center justify-between gap-4 surface p-5"
            >
              <div className="min-w-0">
                <Link
                  className="break-words font-semibold underline"
                  href={`/courses/${course.id}`}
                >
                  {course.title}
                </Link>
                <p className="mt-1 text-sm text-[var(--muted-foreground)]">
                  {levelLabels[course.level]} · Credits {course.credits}
                </p>
                <p className="mt-1 text-sm">
                  Enrolled on{" "}
                  <time dateTime={enrolledAt}>
                    {formatDate.format(new Date(enrolledAt))}
                  </time>
                </p>
              </div>
              <CancelEnrollment id={Number(id)} courseId={course.id} />
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
