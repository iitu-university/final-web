import "server-only";

export function apiFetch(path: string, init?: RequestInit) {
  const apiUrl = process.env.API_URL;
  if (!apiUrl) throw new Error("Укажите API_URL для сервера Next.js");
  return fetch(new URL(path, apiUrl), { ...init, cache: "no-store" });
}

export function authorized(token: string) {
  return { Authorization: `Bearer ${token}` };
}

export async function readProblem(response: Response): Promise<{
  detail?: string;
  errors?: { field: string; message: string }[];
}> {
  if (response.headers.get("content-type")?.includes("application/problem+json")) {
    return response.json();
  }
  return {};
}
