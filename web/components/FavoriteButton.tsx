"use client";

import { useActionState } from "react";
import { saveFavorite } from "@/app/courses/[id]/actions";
import { Button } from "@/components/ui/button";

export function FavoriteButton({
  courseId,
  saved,
  from,
  compact = false,
}: {
  courseId: string;
  saved: boolean;
  from: string;
  compact?: boolean;
}) {
  const [state, action, pending] = useActionState(
    async (previous: { saved: boolean; error?: string }) => {
      const result = await saveFavorite(courseId, !previous.saved, from);
      return result?.error
        ? { saved: previous.saved, error: result.error }
        : { saved: !previous.saved };
    },
    { saved },
  );
  const label = state.saved ? "Remove from favorites" : "Save to favorites";
  return (
    <form action={action} className="relative z-10">
      <Button
        type="submit"
        title={label}
        aria-label={label}
        aria-pressed={state.saved}
        variant="outline"
        size={compact ? "icon" : "default"}
        disabled={pending}
        className="gap-2"
      >
        <svg
          aria-hidden="true"
          className="size-[18px] text-[var(--accent-text)]"
          viewBox="0 0 24 24"
          fill={state.saved ? "currentColor" : "none"}
          stroke="currentColor"
          strokeWidth={1.8}
          strokeLinejoin="round"
        >
          <path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4.5L5 21V4a1 1 0 0 1 1-1Z" />
        </svg>
        {!compact && (state.saved ? "Saved" : "Save")}
      </Button>
      {state.error && (
        <p role="alert" className="mt-1 max-w-40 text-sm">
          {state.error}
        </p>
      )}
    </form>
  );
}
