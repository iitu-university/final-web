"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { apiFetch, authorized, readProblem } from "@/lib/api";
import { verifySession } from "@/lib/dal";
import { loginPath } from "@/lib/redirect";

type ActionState = { error?: string } | undefined;

export async function like(courseId: string): Promise<ActionState> {
  const path = `/courses/${encodeURIComponent(courseId)}`;
  const { token } = await verifySession(path);
  let response: Response;
  try {
    response = await apiFetch(`${path}/like`, { method: "POST", headers: authorized(token) });
  } catch {
    return { error: "The service is temporarily unavailable." };
  }
  if (response.status === 401) redirect(loginPath(path, true));
  if (!response.ok) return { error: (await readProblem(response)).detail ?? "Could not like the course." };
  revalidatePath(path);
  return {};
}

export async function enroll(
  courseId: string, _previous: ActionState, form: FormData,
): Promise<ActionState> {
  const path = `/courses/${encodeURIComponent(courseId)}`;
  const { user, token } = await verifySession(path);
  const studentId = user.role === "admin" ? Number(form.get("studentId")) : user.studentId;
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
  if (!response.ok) return { error: (await readProblem(response)).detail ?? "Could not enroll." };
  revalidatePath(path);
  revalidatePath("/my-courses");
  return {};
}

export async function cancel(
  id: number, courseId: string, fromCatalog: boolean,
): Promise<ActionState> {
  const path = `/courses/${encodeURIComponent(courseId)}`;
  const returnPath = fromCatalog ? path : "/my-courses";
  const { token } = await verifySession(returnPath);
  let response: Response;
  try {
    response = await apiFetch(`/enrollments/${id}`, { method: "DELETE", headers: authorized(token) });
  } catch {
    return { error: "The service is temporarily unavailable." };
  }
  if (response.status === 401) redirect(loginPath(returnPath, true));
  if (!response.ok) return { error: (await readProblem(response)).detail ?? "Could not cancel enrollment." };
  revalidatePath(path);
  revalidatePath("/my-courses");
  return {};
}
