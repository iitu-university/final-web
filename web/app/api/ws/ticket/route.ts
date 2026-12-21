import { apiFetch, authorized } from "@/lib/api";
import { getSession } from "@/lib/dal";

export async function POST(request: Request) {
  const headers = { "Cache-Control": "private, no-store" };
  const origin = request.headers.get("origin");
  if (!origin || origin !== process.env.FRONTEND_ORIGIN)
    return new Response(null, { status: 403, headers });
  try {
    const session = await getSession();
    if (!session) return new Response(null, { status: 401, headers });
    const response = await apiFetch("/ws/ticket", {
      method: "POST",
      headers: authorized(session.token),
    });
    if (!response.ok)
      return new Response(null, { status: response.status, headers });
    const { ticket } = await response.json();
    return Response.json({ ticket }, { headers });
  } catch {
    return new Response(null, { status: 503, headers });
  }
}
