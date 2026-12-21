"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { apiFetch, authorized, readProblem } from "@/lib/api";
import type { CourseLike } from "@/lib/courses";
import { verifySession } from "@/lib/dal";
import { loginPath } from "@/lib/redirect";

type ActionState = { error?: string } | undefined;

export async function setCourseLike(
  courseId: string,
  liked: boolean,
  inCatalog: boolean,
): Promise<CourseLike | { error: string }> {
  const path = `/courses/${encodeURIComponent(courseId)}`;
  const returnPath = inCatalog ? "/courses" : path;
  const { token } = await verifySession(returnPath);
  let response: Response;
  try {
    response = await apiFetch(`${path}/like`, {
      method: liked ? "POST" : "DELETE",
      headers: authorized(token),
    });
  } catch {
    return { error: "The service is temporarily unavailable." };
  }
  if (response.status === 401) redirect(loginPath(returnPath, true));
  if (!response.ok)
    return {
      error:
        (await readProblem(response)).detail ?? "Could not update your like.",
    };
  revalidatePath(path);
  const { likes } = (await response.json()) as Pick<CourseLike, "likes">;
  return { likes, likedByMe: liked };
}

export async function enroll(
  courseId: string,
  _previous: ActionState,
  form: FormData,
): Promise<ActionState> {
  const path = `/courses/${encodeURIComponent(courseId)}`;
  const { user, token } = await verifySession(path);
  const studentId =
    user.role === "admin" ? Number(form.get("studentId")) : user.studentId;
  if (studentId === null || !Number.isSafeInteger(studentId) || studentId < 1) {
    return { error: "Enter a valid student ID." };
  }
  let response: Response;
  try {
    response = await apiFetch("/enrollments", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authorized(token) },
      body: JSON.stringify({ courseId, studentId }),
    });
  } catch {
    return { error: "The service is temporarily unavailable." };
  }
  if (response.status === 401) redirect(loginPath(path, true));
  if (!response.ok)
    return {
      error: (await readProblem(response)).detail ?? "Could not enroll.",
    };
  revalidatePath(path, "layout");
  revalidatePath("/my-courses");
  return {};
}

export async function cancel(
  id: number,
  courseId: string,
  fromCatalog: boolean,
): Promise<ActionState> {
  const path = `/courses/${encodeURIComponent(courseId)}`;
  const returnPath = fromCatalog ? path : "/my-courses";
  const { token } = await verifySession(returnPath);
  let response: Response;
  try {
    response = await apiFetch(`/enrollments/${id}`, {
      method: "DELETE",
      headers: authorized(token),
    });
  } catch {
    return { error: "The service is temporarily unavailable." };
  }
  if (response.status === 401) redirect(loginPath(returnPath, true));
  if (!response.ok)
    return {
      error:
        (await readProblem(response)).detail ?? "Could not cancel enrollment.",
    };
  revalidatePath(path);
  revalidatePath("/my-courses");
  return {};
}

export async function saveFavorite(
  courseId: string,
  saved: boolean,
  from: string,
): Promise<ActionState> {
  const path = `/courses/${encodeURIComponent(courseId)}`;
  const target = from === "/favorites" || from === "/courses" ? from : path;
  const { user, token } = await verifySession(target);
  if (user.role !== "student")
    return { error: "A student account is required." };
  let response: Response;
  try {
    response = await apiFetch(`/favorites/${encodeURIComponent(courseId)}`, {
      method: saved ? "PUT" : "DELETE",
      headers: authorized(token),
    });
  } catch {
    return { error: "Could not save your change. Please try again." };
  }
  if (response.status === 401) redirect(loginPath(target, true));
  if (!response.ok)
    return {
      error:
        (await readProblem(response)).detail ??
        "Could not update your favorites.",
    };
  revalidatePath("/favorites");
  revalidatePath(path);
  revalidatePath("/courses");
}

export async function markCompleted(
  courseId: string,
  lessonId: number,
  completed: boolean,
): Promise<ActionState> {
  const path = `/courses/${encodeURIComponent(courseId)}`;
  const lessonPath = `${path}/lessons/${lessonId}`;
  const { user, token } = await verifySession(lessonPath);
  if (user.role !== "student")
    return { error: "Only enrolled students can update progress." };
  let response: Response;
  try {
    response = await apiFetch(`/lessons/${lessonId}/progress`, {
      method: "PUT",
      headers: { ...authorized(token), "Content-Type": "application/json" },
      body: JSON.stringify({ completed }),
    });
  } catch {
    return { error: "Could not save progress. Please try again." };
  }
  if (response.status === 401) redirect(loginPath(lessonPath, true));
  if (!response.ok)
    return {
      error: (await readProblem(response)).detail ?? "Could not save progress.",
    };
  revalidatePath(lessonPath);
  revalidatePath(path);
  revalidatePath("/my-courses");
}
