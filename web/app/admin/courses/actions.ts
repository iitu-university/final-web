"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { pageSize } from "@/components/Pagination";
import { getAdminSession } from "@/lib/admin";
import { apiFetch, authorized, readProblem } from "@/lib/api";
import { loginPath } from "@/lib/redirect";

type AdminState =
  | { error: string; fields?: Record<string, string> }
  | undefined;
const coursesPath = "/admin/courses";

function lessonsPath(id: string) {
  return `${coursesPath}/${encodeURIComponent(id)}/lessons`;
}

async function mutate(
  path: string,
  endpoint: string,
  method: string,
  body?: object,
): Promise<Response | NonNullable<AdminState>> {
  const session = await getAdminSession(path);
  if (!session) return { error: "Insufficient permissions." };
  let response: Response;
  try {
    response = await apiFetch(endpoint, {
      method,
      headers: {
        ...authorized(session.token),
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    return { error: "The service is temporarily unavailable. Try again." };
  }
  if (response.status === 401) redirect(loginPath(path, true));
  if (!response.ok) {
    const error = await readProblem(response);
    return {
      error: error.detail ?? "The request could not be completed.",
      fields:
        response.status === 409 && endpoint === "/courses" && error.detail
          ? { id: error.detail }
          : Object.fromEntries(
              (error.errors ?? []).map(({ field, message }) => [
                field,
                message,
              ]),
            ),
    };
  }
  return response;
}

function refreshCatalog(id: string) {
  revalidatePath("/");
  revalidatePath("/courses");
  revalidatePath(`/courses/${encodeURIComponent(id)}`);
  revalidatePath(coursesPath);
}

export async function saveCourse(
  id: string | null,
  _state: AdminState,
  form: FormData,
): Promise<AdminState> {
  const courseId = id ?? String(form.get("id") ?? "");
  const result = await mutate(
    coursesPath,
    id ? `/courses/${encodeURIComponent(id)}` : "/courses",
    id ? "PUT" : "POST",
    {
      ...(id ? {} : { id: courseId }),
      title: String(form.get("title") ?? ""),
      description: String(form.get("description") ?? ""),
      credits: Number(form.get("credits")),
      level: form.get("level"),
      isElective: form.has("isElective"),
    },
  );
  if (!(result instanceof Response)) return result;
  refreshCatalog(courseId);
  redirect(`${coursesPath}?saved=1`);
}

export async function deleteCourse(id: string): Promise<AdminState> {
  const result = await mutate(
    coursesPath,
    `/courses/${encodeURIComponent(id)}`,
    "DELETE",
  );
  if (!(result instanceof Response)) return result;
  refreshCatalog(id);
}

export async function saveLesson(
  courseId: string,
  id: number | null,
  _state: AdminState,
  form: FormData,
): Promise<AdminState> {
  const path = lessonsPath(courseId);
  const session = await getAdminSession(path);
  if (!session) return { error: "Insufficient permissions." };
  const minutes = Number(form.get("minutes"));
  const seconds = Number(form.get("seconds"));
  const duration = minutes * 60 + seconds;
  if (
    !Number.isInteger(minutes) ||
    !Number.isInteger(seconds) ||
    minutes < 0 ||
    seconds < 0 ||
    seconds > 59 ||
    duration < 1 ||
    duration > 21600
  ) {
    const message = "Enter a duration from 1 second to 360 minutes.";
    return { error: message, fields: { durationSeconds: message } };
  }
  const position = form.get("position");
  const result = await mutate(
    path,
    id === null
      ? `/courses/${encodeURIComponent(courseId)}/lessons`
      : `/lessons/${id}`,
    id === null ? "POST" : "PUT",
    {
      title: String(form.get("title") ?? ""),
      description: String(form.get("description") ?? ""),
      durationSeconds: duration,
      isPreview: form.has("isPreview"),
      ...(id !== null || position ? { position: Number(position) } : {}),
    },
  );
  if (!(result instanceof Response)) return result;
  refreshCatalog(courseId);
  revalidatePath(path);
  const { id: savedId } = await result.json();
  const outline = await apiFetch(
    `/courses/${encodeURIComponent(courseId)}/lessons?around_id=${savedId}&page_size=1`,
    { headers: authorized(session.token) },
  );
  const page =
    Math.floor(Number(outline.headers.get("X-Page-Offset")) / pageSize) + 1;
  redirect(`${path}?saved=1&page=${page}#lessons-list`);
}

export async function deleteLesson(
  courseId: string,
  id: number,
): Promise<AdminState> {
  const path = lessonsPath(courseId);
  const result = await mutate(path, `/lessons/${id}`, "DELETE");
  if (!(result instanceof Response)) return result;
  refreshCatalog(courseId);
  revalidatePath(path);
}
