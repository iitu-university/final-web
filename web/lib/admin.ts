import "server-only";
import { verifySession } from "@/lib/dal";

export async function getAdminSession(path: string) {
  const session = await verifySession(path);
  return session.user.role === "admin" ? session : null;
}

export function maxVideoMb() {
  return Number(process.env.MAX_VIDEO_MB ?? 50);
}
