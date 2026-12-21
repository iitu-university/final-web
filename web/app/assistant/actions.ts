"use server";

import { redirect } from "next/navigation";
import { verifySession } from "@/lib/dal";
import { apiFetch, authorized, readProblem } from "@/lib/api";
import { loginPath } from "@/lib/redirect";

export type Task = "search" | "recommend" | "ask";
type ResultLink = {
  courseId: string;
  title: string;
  reason?: string;
  score?: number;
};
export type Result = {
  input: string;
  error?: string;
  answer?: string;
  items?: ResultLink[];
  mode?: string;
  page?: number;
  pages?: number;
};

export async function consult(
  task: Task,
  previous: Result,
  form: FormData,
): Promise<Result> {
  const { token } = await verifySession("/assistant");
  const input = String(form.get("input") ?? "").trim();
  const search = task === "search";
  if (
    !["search", "recommend", "ask"].includes(task) ||
    input.length < (search ? 2 : 3) ||
    input.length > (search ? 200 : 500)
  )
    return {
      input,
      error: search
        ? "Enter 2 to 200 characters."
        : "Enter 3 to 500 characters.",
    };
  const requested = Number(form.get("page"));
  const page =
    search &&
    input === previous.input &&
    Number.isSafeInteger(requested) &&
    requested > 0
      ? requested
      : 1;
  const url = search
    ? `/search?q=${encodeURIComponent(input)}&limit=5&page=${page}`
    : `/ai/${task}`;
  let response: Response;
  try {
    response = await apiFetch(
      url,
      search
        ? { headers: authorized(token) }
        : {
            method: "POST",
            headers: {
              ...authorized(token),
              "Content-Type": "application/json",
            },
            body: JSON.stringify(
              task === "ask" ? { question: input } : { interests: input },
            ),
          },
    );
  } catch {
    return {
      input,
      error: "The assistant is unavailable. Try again in a moment.",
    };
  }
  if (response.status === 401) redirect(loginPath("/assistant", true));
  if (!response.ok) {
    const problem = await readProblem(response);
    return {
      input,
      error:
        problem.errors?.[0]?.message ??
        problem.detail ??
        "The request failed. Please try again.",
    };
  }
  const data = await response.json();
  if (search)
    return {
      input,
      items: data,
      page,
      pages: Math.ceil(Number(response.headers.get("X-Total-Count")) / 5),
    };
  if (task === "ask")
    return { input, answer: data.answer, items: data.sources };
  const recommendations: { courseId: string; reason: string }[] =
    data.recommendations;
  const items = await Promise.all(
    recommendations.map(async (item) => {
      const details = await apiFetch(
        `/courses/${encodeURIComponent(item.courseId)}`,
      ).catch(() => null);
      const title: string = details?.ok
        ? (await details.json()).title
        : item.courseId;
      return { ...item, title };
    }),
  );
  return { input, items, mode: data.mode };
}
