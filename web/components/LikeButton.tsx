"use client";

import { useActionState } from "react";
import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { setCourseLike } from "@/app/courses/[id]/actions";
import type { CourseLike } from "@/lib/courses";

const buttonClass = "w-24 shrink-0 gap-2";

export function GuestLikeButton({ href }: { href: string }) {
  return (
    <Link
      href={href}
      className={buttonVariants({ variant: "outline", className: buttonClass })}
      aria-label="Log in to like course"
    >
      <LikeIcon liked={false} />
      Like
    </Link>
  );
}

function LikeIcon({ liked }: { liked: boolean }) {
  return (
    <span
      aria-hidden="true"
      className="text-lg leading-none text-rose-500 dark:text-rose-400"
    >
      {liked ? "♥" : "♡"}
    </span>
  );
}

export function LikeButton({
  courseId,
  liked,
  onChange,
}: {
  courseId: string;
  liked: boolean;
  onChange?: (like: CourseLike) => void;
}) {
  const [error, action, pending] = useActionState(async () => {
    const result = await setCourseLike(courseId, !liked, Boolean(onChange));
    if ("error" in result) return result.error;
    onChange?.(result);
    return null;
  }, null);
  return (
    <form action={action}>
      <Button
        type="submit"
        variant="outline"
        className={buttonClass}
        aria-label="Like course"
        aria-pressed={liked}
        aria-busy={pending}
        disabled={pending}
      >
        <LikeIcon liked={liked} />
        {liked ? "Liked" : "Like"}
      </Button>
      {error && (
        <p
          role="alert"
          className="mt-2 max-w-36 text-sm text-red-700 dark:text-red-400"
        >
          {error}
        </p>
      )}
    </form>
  );
}
