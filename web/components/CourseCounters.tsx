"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { loginPath } from "@/lib/redirect";

type Counts = { likes: number; enrolledCount: number };

export function CourseCounters({
  id,
  initial,
  signedIn,
}: {
  id: string;
  initial: Counts;
  signedIn: boolean;
}) {
  const router = useRouter();
  const [counts, setCounts] = useState(initial);
  const [online, setOnline] = useState(false);

  useEffect(() => {
    if (!signedIn) return;
    let socket: WebSocket | undefined;
    let retry: ReturnType<typeof setTimeout>;
    let delay = 1000;
    let revision = 0;
    const controller = new AbortController();
    const { signal } = controller;

    function reconnect() {
      if (signal.aborted) return;
      setOnline(false);
      retry = setTimeout(connect, delay);
      delay = Math.min(delay * 2, 30000);
    }

    async function sync(current: WebSocket) {
      const atStart = revision;
      try {
        const response = await fetch(
          `${process.env.NEXT_PUBLIC_API_URL}/courses/${id}`,
          { cache: "no-store", signal, credentials: "omit" },
        );
        if (response.status === 404) return router.refresh();
        if (!response.ok) throw new Error("No course data");
        const data: Counts = await response.json();
        if (!signal.aborted && current === socket && revision === atStart)
          setCounts(data);
      } catch {
        current.close();
      }
    }

    async function connect() {
      try {
        const response = await fetch("/api/ws/ticket", {
          method: "POST",
          signal,
        });
        if (response.status === 401)
          return router.replace(loginPath(`/courses/${id}`, true));
        if (!response.ok) throw new Error("Ticket unavailable");
        const { ticket } = await response.json();
        if (signal.aborted) return;
        const url = new URL(process.env.NEXT_PUBLIC_WS_URL!);
        url.searchParams.set("ticket", ticket);
        const current = new WebSocket(url);
        socket = current;
        current.onopen = () => {
          setOnline(true);
          delay = 1000;
          void sync(current);
        };
        current.onclose = reconnect;
        current.onmessage = ({ data }) => {
          const event = JSON.parse(data);
          if (event.courseId !== id) return;
          revision++;
          if (event.type === "course.liked")
            setCounts((prev) => ({ ...prev, likes: event.likes }));
          else if (
            event.type === "enrollment.created" ||
            event.type === "enrollment.deleted"
          )
            setCounts((prev) => ({ ...prev, enrolledCount: event.enrolled }));
          else if (
            event.type === "course.updated" ||
            event.type === "course.deleted"
          )
            router.refresh();
        };
      } catch {
        reconnect();
      }
    }

    void connect();
    return () => {
      controller.abort();
      clearTimeout(retry);
      socket?.close();
    };
  }, [id, signedIn, router]);

  return (
    <div
      aria-live="polite"
      aria-atomic="true"
      className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm tabular-nums"
    >
      <span>
        <strong>{counts.enrolledCount}</strong> enrolled
      </span>
      <span>
        <strong>{counts.likes}</strong> {counts.likes === 1 ? "like" : "likes"}
      </span>
      {signedIn && (
        <span className="inline-flex items-center gap-1.5 text-xs text-[var(--muted-foreground)]">
          <span
            className={`size-2 rounded-full ${online ? "bg-emerald-500" : "bg-amber-500"}`}
          />
          {online ? "online" : "reconnecting…"}
        </span>
      )}
    </div>
  );
}
