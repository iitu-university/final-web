import type { NextRequest } from "next/server";
import { apiFetch, authorized } from "@/lib/api";
import { readCatalog } from "@/lib/courses";
import { getSession } from "@/lib/dal";

export async function GET(request: NextRequest) {
  const session = await getSession();
  const response = await apiFetch(`/courses?${request.nextUrl.searchParams}`, {
    headers: session ? authorized(session.token) : undefined,
  });
  if (!response.ok) return new Response(null, { status: response.status });
  return Response.json(await readCatalog(response), {
    headers: { "Cache-Control": "private, no-store" },
  });
}
