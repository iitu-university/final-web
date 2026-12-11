export function safeNext(value: unknown, fallback = "/my-courses") {
  if (typeof value !== "string" || !value.startsWith("/")) return fallback;
  try {
    const base = "https://catalog.invalid";
    const path = decodeURIComponent(value.split(/[?#]/, 1)[0]);
    if (path.startsWith("//") || /[\\\u0000-\u001f\u007f]/.test(path))
      return fallback;
    const parsed = new URL(value, base);
    if (
      parsed.origin !== base ||
      parsed.pathname.startsWith("//") ||
      parsed.pathname === "/login" ||
      parsed.pathname === "/register"
    )
      return fallback;
    return parsed.pathname + parsed.search + parsed.hash;
  } catch {
    return fallback;
  }
}

export function loginPath(next: string, expired = false) {
  const query = new URLSearchParams({ next: safeNext(next) });
  if (expired) query.set("reason", "session");
  return `/login?${query}`;
}
