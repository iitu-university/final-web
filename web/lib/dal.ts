import "server-only";
import { cache } from "react";
import { redirect } from "next/navigation";
import { apiFetch, authorized } from "@/lib/api";
import { loginPath } from "@/lib/redirect";
import { readToken } from "@/lib/session";

type CurrentUser = {
  id: number;
  email: string;
  role: "student" | "admin";
  studentId: number | null;
};

export const getSession = cache(async () => {
  const token = await readToken();
  if (!token) return null;

  const response = await apiFetch("/me", { headers: authorized(token) });
  if (response.status === 401) return null;
  if (!response.ok) throw new Error("Could not verify your session");

  const user: CurrentUser = await response.json();
  return { user, token };
});

export async function verifySession(path: string) {
  const session = await getSession();
  if (!session) redirect(loginPath(path, true));
  return session;
}
