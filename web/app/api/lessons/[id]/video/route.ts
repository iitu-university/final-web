import { revalidatePath } from "next/cache";
import type { NextRequest } from "next/server";
import { maxVideoMb } from "@/lib/admin";
import { apiFetch, authorized } from "@/lib/api";
import { getSession } from "@/lib/dal";

type Context = { params: Promise<{ id: string }> };

function problem(status: number, code: string, detail: string) {
  return Response.json(
    { type: `https://example.com/problems/${code}`, status, detail },
    {
      status,
      headers: {
        "Content-Type": "application/problem+json",
        "Cache-Control": "private, no-store",
      },
    },
  );
}

function forward(response: Response) {
  const headers = new Headers({
    "Cache-Control": "private, no-store",
    "X-Content-Type-Options": "nosniff",
  });
  for (const key of [
    "content-type",
    "content-length",
    "accept-ranges",
    "content-range",
    "www-authenticate",
  ]) {
    const value = response.headers.get(key);
    if (value !== null) headers.set(key, value);
  }
  return new Response(response.body, { status: response.status, headers });
}

export async function PUT(request: NextRequest, { params }: Context) {
  const origin = request.headers.get("origin");
  if (!origin || origin !== process.env.FRONTEND_ORIGIN) {
    return problem(403, "forbidden", "The request origin is not allowed.");
  }
  const session = await getSession();
  if (!session)
    return problem(401, "authentication-required", "Log in to your account.");
  if (session.user.role !== "admin")
    return problem(403, "forbidden", "Insufficient permissions.");
  if (!request.body)
    return problem(
      415,
      "unsupported-video-type",
      "Upload an MP4, WebM, or MOV video.",
    );
  const limit = maxVideoMb();
  const length = request.headers.get("content-length");
  if (length && Number(length) > limit * 1024 * 1024) {
    return problem(
      413,
      "video-too-large",
      `Video exceeds the ${limit} MiB limit.`,
    );
  }
  const { id } = await params;
  const init: RequestInit & { duplex: "half" } = {
    method: "PUT",
    headers: {
      ...authorized(session.token),
      "Content-Type": "application/octet-stream",
    },
    body: request.body,
    duplex: "half",
    signal: request.signal,
  };
  try {
    const response = await apiFetch(
      `/lessons/${encodeURIComponent(id)}/video`,
      init,
    );
    if (response.ok) {
      revalidatePath("/");
      revalidatePath("/courses");
      revalidatePath("/courses/[id]", "page");
      revalidatePath("/admin/courses/[id]/lessons", "page");
    }
    return forward(response);
  } catch {
    return problem(
      503,
      "video-unavailable",
      "Could not upload the video. Try again.",
    );
  }
}

export async function GET(request: NextRequest, { params }: Context) {
  const session = await getSession();
  if (!session)
    return problem(401, "authentication-required", "Log in to your account.");
  const { id } = await params;
  const range = request.headers.get("range");
  try {
    const response = await apiFetch(
      `/lessons/${encodeURIComponent(id)}/video`,
      {
        headers: {
          ...authorized(session.token),
          ...(range ? { Range: range } : {}),
        },
        signal: request.signal,
      },
    );
    return forward(response);
  } catch {
    return problem(
      503,
      "video-unavailable",
      "Could not load the video. Try again.",
    );
  }
}
