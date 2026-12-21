"use client";

import { useActionState, useState } from "react";
import { markCompleted } from "@/app/courses/[id]/actions";
import { Button } from "@/components/ui/button";

export function LessonPlayer({
  courseId,
  lessonId,
  title,
  completed,
}: {
  courseId: string;
  lessonId: number;
  title: string;
  completed: boolean | null;
}) {
  const [failed, setFailed] = useState(false);
  const [message, toggle, pending] = useActionState(async () => {
    const result = await markCompleted(courseId, lessonId, !completed);
    return result?.error;
  }, undefined);
  return (
    <>
      <video
        controls
        preload="metadata"
        playsInline
        aria-label={title}
        className="aspect-video w-full rounded-xl bg-black"
        src={`/api/lessons/${lessonId}/video`}
        onError={() => setFailed(true)}
        onLoadedData={() => setFailed(false)}
      >
        Your browser does not support embedded video.
      </video>
      {failed && (
        <p role="alert" className="mt-3 text-sm text-red-700 dark:text-red-400">
          The video could not be loaded. Check your connection and session, then
          reload the lesson.
        </p>
      )}
      {completed !== null && (
        <form
          action={toggle}
          className="mt-4 flex flex-wrap items-center gap-3"
        >
          <Button
            type="submit"
            variant={completed ? "secondary" : "outline"}
            aria-pressed={completed}
            aria-busy={pending}
            disabled={pending}
            className="min-w-40 gap-2"
          >
            <span aria-hidden>{completed ? "✓" : "○"}</span>
            {pending ? "Saving…" : completed ? "Completed" : "Mark completed"}
          </Button>
          <span
            role="status"
            className="text-sm text-[var(--muted-foreground)]"
          >
            {completed ? "Saved in My courses" : "Not completed yet"}
          </span>
          {message && (
            <p role="alert" className="text-sm">
              {message}
            </p>
          )}
        </form>
      )}
    </>
  );
}
