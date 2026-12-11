"use server";

import { redirect } from "next/navigation";
import { apiFetch, readProblem } from "@/lib/api";
import { safeNext } from "@/lib/redirect";
import { saveToken } from "@/lib/session";

type AuthState =
  | {
      error: string;
      email: string;
      name?: string;
      fields?: Record<string, string>;
    }
  | undefined;

async function authenticate(
  endpoint: "login" | "register",
  form: FormData,
): Promise<AuthState> {
  const email = String(form.get("email") ?? "").trim();
  const password = String(form.get("password") ?? "");
  const name =
    endpoint === "register" ? String(form.get("name") ?? "").trim() : undefined;
  let response: Response;
  try {
    response = await apiFetch(`/auth/${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password, name }),
    });
  } catch {
    return {
      error: "Sign-in is temporarily unavailable. Please try again.",
      email,
      name,
    };
  }
  if (!response.ok) {
    const problem = await readProblem(response);
    const fields = Object.fromEntries(
      (problem.errors ?? []).map(({ field, message }) => [field, message]),
    );
    if (response.status === 409 && problem.detail)
      fields.email = problem.detail;
    return {
      error: problem.detail ?? "The request could not be completed",
      email,
      name,
      fields,
    };
  }
  const {
    access_token,
    expires_in,
  }: { access_token: string; expires_in: number } = await response.json();
  await saveToken(access_token, expires_in);
  redirect(safeNext(form.get("next")));
}

export async function login(_state: AuthState, form: FormData) {
  return authenticate("login", form);
}

export async function register(_state: AuthState, form: FormData) {
  return authenticate("register", form);
}
