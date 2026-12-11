"use client";

import { useId, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";

export function VideoUpload({
  lessonId,
  hasVideo,
  limit,
}: {
  lessonId: number;
  hasVideo: boolean;
  limit: number;
}) {
  const input = useRef<HTMLInputElement>(null);
  const id = useId();
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);
  const label = hasVideo ? "Replace video" : "Upload video";

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const file = input.current?.files?.[0];
    if (!file) return;
    setError("");
    setSuccess(false);
    if (!file.size || file.size > limit * 1024 * 1024) {
      setError(
        file.size
          ? `Video exceeds the ${limit} MiB limit.`
          : "Choose a non-empty video.",
      );
      return;
    }
    setPending(true);
    try {
      const response = await fetch(`/api/lessons/${lessonId}/video`, {
        method: "PUT",
        body: file,
      });
      if (!response.ok) {
        const detail = (await response.json().catch(() => null))?.detail;
        setError(
          typeof detail === "string"
            ? detail
            : "Could not upload the video. Try again.",
        );
        return;
      }
      if (input.current) input.current.value = "";
      setSuccess(true);
      router.refresh();
    } catch {
      setError(
        "Could not upload the video. Check your connection and try again.",
      );
    } finally {
      setPending(false);
    }
  }

  return (
    <details className="mt-2 w-56">
      <summary className="cursor-pointer text-sm font-semibold text-[var(--accent-text)]">
        {label}
      </summary>
      <form
        onSubmit={upload}
        className="mt-2 grid gap-2 whitespace-normal"
        aria-busy={pending}
      >
        <label htmlFor={id} className="text-sm font-semibold">
          Video file
        </label>
        <input
          ref={input}
          id={id}
          type="file"
          accept=".mp4,.webm,.mov,video/mp4,video/webm,video/quicktime"
          required
          disabled={pending}
          aria-invalid={Boolean(error)}
          aria-describedby={`${id}-hint${error ? ` ${id}-error` : ""}`}
          className="block w-full text-sm file:mr-2 file:rounded-md file:border-0 file:bg-[var(--muted)] file:px-2 file:py-1"
        />
        <p id={`${id}-hint`} className="text-xs text-[var(--muted-foreground)]">
          MP4, WebM, or MOV · up to {limit} MiB
        </p>
        {error && (
          <p
            id={`${id}-error`}
            role="alert"
            className="text-sm text-red-700 dark:text-red-400"
          >
            {error}
          </p>
        )}
        {success && (
          <p role="status" className="text-sm">
            Video saved.
          </p>
        )}
        <Button type="submit" size="sm" disabled={pending}>
          {pending ? "Uploading…" : label}
        </Button>
        {pending && (
          <progress aria-label="Uploading video" className="w-full" />
        )}
      </form>
    </details>
  );
}
