import { Pagination, pageNumber, pageSize } from "@/components/Pagination";
import Link from "next/link";
import { notFound } from "next/navigation";
import { AccessDenied } from "@/components/admin/AccessDenied";
import { DeleteButton } from "@/components/admin/DeleteButton";
import { Editor } from "@/components/admin/Editor";
import { VideoUpload } from "@/components/admin/VideoUpload";
import { getAdminSession, maxVideoMb } from "@/lib/admin";
import { apiFetch, authorized } from "@/lib/api";
import type { CourseDetail } from "@/lib/courses";
import {
  formatDuration,
  type AdminLesson,
  type AdminLessonSummary,
} from "@/lib/lessons";
import { deleteLesson, saveLesson } from "../../actions";

export default async function AdminLessonsPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ edit?: string; saved?: string; page?: string }>;
}) {
  const { id } = await params;
  const { edit, saved, page: rawPage } = await searchParams;
  const page = pageNumber(rawPage);
  const path = `/admin/courses/${encodeURIComponent(id)}/lessons`;
  const session = await getAdminSession(path);
  if (!session) return <AccessDenied />;
  if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(id) || id.length > 64) notFound();
  const headers = authorized(session.token);
  const [courseResponse, listResponse] = await Promise.all([
    apiFetch(`/courses/${id}`, { headers }),
    apiFetch(`/courses/${id}/lessons?page=${page}&page_size=${pageSize}`, {
      headers,
    }),
  ]);
  if (courseResponse.status === 404 || listResponse.status === 404) notFound();
  if (!courseResponse.ok || !listResponse.ok)
    throw new Error("Could not load the lessons");
  const course: CourseDetail = await courseResponse.json();
  const lessons: AdminLessonSummary[] = await listResponse.json();
  const total = Number(listResponse.headers.get("X-Total-Count"));
  let lesson: AdminLesson | undefined;
  if (edit) {
    const selected = lessons.find((item) => String(item.id) === edit);
    if (!selected) notFound();
    const response = await apiFetch(`/lessons/${selected.id}`, { headers });
    if (response.status === 404) notFound();
    if (!response.ok) throw new Error("Could not load the lesson");
    lesson = await response.json();
  }
  const duration = lesson?.durationSeconds ?? 0;
  const limit = maxVideoMb();

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
      <Link
        href="/admin/courses"
        className="text-sm font-semibold text-[var(--accent-text)] hover:underline"
      >
        Manage courses
      </Link>
      <h1 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">
        Lessons · {course.title}
      </h1>
      {saved && (
        <p role="status" className="mt-3 text-sm text-[var(--accent-text)]">
          Lesson saved.
        </p>
      )}
      <div className="mt-6 grid gap-5">
        <Editor
          key={lesson?.id ?? "draft"}
          title={lesson ? "Save lesson" : "Create lesson"}
          save={saveLesson.bind(null, id, lesson?.id ?? null)}
          exitHref={lesson ? `${path}?page=${page}` : undefined}
          lesson
          initial={{
            title: lesson?.title ?? "",
            description: lesson?.description ?? "",
            position: String(lesson?.position ?? ""),
            minutes: String(Math.floor(duration / 60)),
            seconds: String(duration % 60),
            isPreview: lesson?.isPreview ?? false,
          }}
          fields={[
            {
              name: "title",
              label: "Title",
              required: true,
              minLength: 3,
              maxLength: 120,
            },
            {
              name: "position",
              label: "Order",
              type: "number",
              min: 1,
              max: 2147483647,
              required: Boolean(lesson),
            },
            {
              name: "minutes",
              label: "Duration (minutes)",
              type: "number",
              min: 0,
              max: 360,
              required: true,
            },
            {
              name: "seconds",
              label: "Duration (seconds)",
              type: "number",
              min: 0,
              max: 59,
              required: true,
            },
            {
              name: "description",
              label: "Description",
              type: "textarea",
              maxLength: 2000,
            },
            {
              name: "isPreview",
              label: "Allow signed-in users to preview this lesson",
              type: "checkbox",
            },
          ]}
        />
        <section
          aria-labelledby="lessons-list"
          className="surface min-w-0 p-5 sm:p-6"
        >
          <h2 id="lessons-list" className="text-xl font-semibold">
            Lessons ({total})
          </h2>
          <p className="mt-2 text-sm text-[var(--muted-foreground)]">
            Save the lesson first, then upload an MP4 or WebM video up to{" "}
            {limit} MiB.
          </p>
          {lessons.length === 0 ? (
            <p className="mt-3 text-[var(--muted-foreground)]">
              No lessons yet.
            </p>
          ) : (
            <div
              className="mt-3 overflow-x-auto"
              tabIndex={0}
              role="region"
              aria-label="Lesson table"
            >
              <table className="w-full text-left text-sm">
                <thead className="text-[var(--muted-foreground)]">
                  <tr>
                    {[
                      "Order",
                      "Title",
                      "Duration",
                      "Preview",
                      "Video",
                      "Actions",
                    ].map((label) => (
                      <th key={label} scope="col" className="px-2 py-3">
                        {label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {lessons.map((item) => (
                    <tr key={item.id} className="border-t align-top">
                      <td className="px-2 py-3">{item.position}</td>
                      <th
                        scope="row"
                        className="min-w-32 px-2 py-3 font-semibold break-words"
                      >
                        {item.title}
                      </th>
                      <td className="px-2 py-3">
                        {formatDuration(item.durationSeconds)}
                      </td>
                      <td className="px-2 py-3">
                        {item.isPreview ? "Yes" : "No"}
                      </td>
                      <td className="px-2 py-3">
                        {item.hasVideo ? (
                          <Link
                            href={`/api/lessons/${item.id}/video`}
                            className="font-medium underline"
                          >
                            {item.videoType?.toUpperCase()} ·{" "}
                            {((item.videoSize ?? 0) / 1024).toFixed(1)} KiB
                          </Link>
                        ) : (
                          <span className="font-medium text-[var(--muted-foreground)]">
                            No video (draft)
                          </span>
                        )}
                        <VideoUpload
                          lessonId={item.id}
                          hasVideo={item.hasVideo}
                          limit={limit}
                        />
                      </td>
                      <td className="px-2 py-3">
                        <div className="flex flex-wrap items-center gap-3">
                          <Link
                            className="font-semibold underline"
                            href={`${path}?page=${page}&edit=${item.id}#editor`}
                          >
                            Edit
                          </Link>
                          <DeleteButton
                            label={`Delete ${item.title}`}
                            description="This permanently removes the lesson, its video, and completion records."
                            remove={deleteLesson.bind(null, id, item.id)}
                          />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pagination
            path={path}
            page={page}
            total={total}
            label="Lesson management pages"
            anchor="#lessons-list"
          />
        </section>
      </div>
    </main>
  );
}
