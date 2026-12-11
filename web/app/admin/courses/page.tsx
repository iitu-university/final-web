import Link from "next/link";
import { notFound } from "next/navigation";
import { AccessDenied } from "@/components/admin/AccessDenied";
import { DeleteButton } from "@/components/admin/DeleteButton";
import { Editor } from "@/components/admin/Editor";
import { getAdminSession } from "@/lib/admin";
import { apiFetch, authorized } from "@/lib/api";
import { levelLabels, readCatalog, type CourseDetail } from "@/lib/courses";
import { deleteCourse, saveCourse } from "./actions";

const path = "/admin/courses";
const pageSize = 25;

export default async function AdminCoursesPage({
  searchParams,
}: {
  searchParams: Promise<{ edit?: string; page?: string; saved?: string }>;
}) {
  const { edit, page, saved } = await searchParams;
  const currentPage = /^\d{1,8}$/.test(page ?? "")
    ? Math.max(1, Number(page))
    : 1;
  const back = currentPage === 1 ? path : `${path}?page=${currentPage}`;
  const session = await getAdminSession(back);
  if (!session) return <AccessDenied />;
  const catalog = await readCatalog(
    await apiFetch(
      `/courses?sort=title&page_size=${pageSize}&page=${currentPage}`,
    ),
  );
  let course: CourseDetail | undefined;
  if (edit) {
    if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(edit) || edit.length > 64) notFound();
    const response = await apiFetch(`/courses/${edit}`, {
      headers: authorized(session.token),
    });
    if (response.status === 404) notFound();
    if (!response.ok) throw new Error("Could not load the course");
    course = await response.json();
  }

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
      <Link
        href="/account"
        className="text-sm font-semibold text-[var(--accent-text)] hover:underline"
      >
        Account
      </Link>
      <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">
        Manage courses
      </h1>
      {saved && (
        <p role="status" className="mt-3 text-sm text-[var(--accent-text)]">
          Course saved.
        </p>
      )}
      <div className="mt-6 grid gap-5">
        <Editor
          key={course?.id ?? "new"}
          title={course ? "Save course" : "Create course"}
          save={saveCourse.bind(null, course?.id ?? null)}
          exitHref={course ? back : undefined}
          initial={{
            id: course?.id ?? "",
            title: course?.title ?? "",
            description: course?.description ?? "",
            credits: String(course?.credits ?? 5),
            level: course?.level ?? "beginner",
            isElective: course?.isElective ?? false,
          }}
          fields={[
            {
              name: "id",
              label: "Course ID",
              required: !course,
              readOnly: Boolean(course),
              maxLength: 64,
              pattern: "[a-z0-9]+(-[a-z0-9]+)*",
            },
            {
              name: "title",
              label: "Title",
              required: true,
              minLength: 3,
              maxLength: 120,
            },
            {
              name: "credits",
              label: "Credits",
              type: "number",
              min: 1,
              max: 2147483647,
              required: true,
            },
            {
              name: "level",
              label: "Level",
              type: "select",
              options: Object.keys(levelLabels),
              required: true,
            },
            {
              name: "description",
              label: "Description",
              type: "textarea",
              maxLength: 2000,
            },
            { name: "isElective", label: "Elective", type: "checkbox" },
          ]}
        />
        <section
          aria-labelledby="courses-list"
          className="surface min-w-0 p-5 sm:p-6"
        >
          <h2 id="courses-list" className="text-xl font-semibold">
            Courses ({catalog.total})
          </h2>
          {catalog.courses.length === 0 ? (
            <p className="mt-3 text-[var(--muted-foreground)]">
              No courses on this page.
            </p>
          ) : (
            <div
              className="mt-3 overflow-x-auto"
              tabIndex={0}
              role="region"
              aria-label="Course table"
            >
              <table className="w-full text-left text-sm">
                <thead className="text-[var(--muted-foreground)]">
                  <tr>
                    {["Course", "Level", "Credits", "Type", "Actions"].map(
                      (label) => (
                        <th key={label} scope="col" className="px-2 py-3">
                          {label}
                        </th>
                      ),
                    )}
                  </tr>
                </thead>
                <tbody>
                  {catalog.courses.map((item) => (
                    <tr key={item.id} className="border-t">
                      <th
                        scope="row"
                        className="min-w-40 px-2 py-3 font-semibold break-words"
                      >
                        <Link
                          href={`/courses/${item.id}`}
                          className="hover:underline"
                        >
                          {item.title}
                        </Link>
                      </th>
                      <td className="px-2 py-3">{levelLabels[item.level]}</td>
                      <td className="px-2 py-3">{item.credits}</td>
                      <td className="px-2 py-3">
                        {item.isElective ? "Elective" : "Required"}
                      </td>
                      <td className="px-2 py-3">
                        <div className="flex flex-wrap items-center gap-3">
                          <Link
                            className="font-semibold underline"
                            href={`${path}?page=${currentPage}&edit=${item.id}#editor`}
                          >
                            Edit
                          </Link>
                          <Link
                            className="font-semibold underline"
                            href={`${path}/${item.id}/lessons`}
                          >
                            Lessons
                          </Link>
                          <DeleteButton
                            label={`Delete ${item.title}`}
                            description="This deletes the course and its lessons and videos. Courses with enrollments cannot be deleted."
                            remove={deleteCourse.bind(null, item.id)}
                          />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {(currentPage > 1 || currentPage * pageSize < catalog.total) && (
            <nav
              aria-label="Course management pages"
              className="mt-4 flex flex-wrap gap-4 text-sm font-semibold"
            >
              {currentPage > 1 && (
                <Link
                  className="underline"
                  href={`${path}?page=${currentPage - 1}`}
                >
                  Previous
                </Link>
              )}
              <span>Page {currentPage}</span>
              {currentPage * pageSize < catalog.total && (
                <Link
                  className="underline"
                  href={`${path}?page=${currentPage + 1}`}
                >
                  Next
                </Link>
              )}
            </nav>
          )}
        </section>
      </div>
    </main>
  );
}
