import { NextResponse, type NextRequest } from "next/server";
import { loginPath } from "@/lib/redirect";
import { SESSION_COOKIE } from "@/lib/session-cookie";

const permissionsPolicy = [
  "camera=()",
  "microphone=()",
  "geolocation=()",
  "payment=()",
  "usb=()",
  "browsing-topics=()",
].join(", ");

export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const isDev = process.env.NODE_ENV === "development";
  const production = process.env.APP_ENV === "production";
  const publicApi = process.env.NEXT_PUBLIC_API_URL;
  const wsUrl = process.env.NEXT_PUBLIC_WS_URL;
  const connections = [publicApi, wsUrl].filter(Boolean).join(" ");
  const csp = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDev ? " 'unsafe-eval'" : ""}`,
    `style-src 'self' 'nonce-${nonce}'`,
    `connect-src 'self' ${connections}`,
    "img-src 'self' data: blob:",
    "font-src 'self'",
    "form-action 'self'",
    "object-src 'none'",
    "media-src 'self'",
    "base-uri 'self'",
    "frame-ancestors 'none'",
    ...(production ? ["upgrade-insecure-requests"] : []),
  ].join("; ");

  const { pathname, search } = request.nextUrl;
  const protectedPath =
    /^\/courses\/[^/]+\/lessons\//.test(pathname) ||
    ["/favorites", "/account", "/my-courses", "/assistant", "/admin"].some(
      (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
    );
  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("Content-Security-Policy", csp);
  const response =
    protectedPath && !request.cookies.has(SESSION_COOKIE)
      ? NextResponse.redirect(
          new URL(loginPath(pathname + search, true), request.url),
        )
      : NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  response.headers.set("X-Content-Type-Options", "nosniff");
  response.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  // The site never needs these browser features; the video player keeps fullscreen.
  response.headers.set("Permissions-Policy", permissionsPolicy);
  response.headers.set("Cross-Origin-Opener-Policy", "same-origin");
  if (production)
    response.headers.set("Strict-Transport-Security", "max-age=31536000");
  return response;
}

export const config = {
  matcher: ["/((?!api/|_next/static|_next/image|favicon.ico).*)"],
};
