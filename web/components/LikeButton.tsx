"use client";

import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { like } from "@/app/courses/[id]/actions";

export function LikeButton({ courseId }: { courseId: string }) {
  const [state, action, pending] = useActionState(like.bind(null, courseId), undefined);
  return (
    <form action={action}>
      <Button type="submit" variant="outline" aria-busy={pending} disabled={pending}>
        {pending ? "Сохраняем…" : "Лайк"}
      </Button>
      {state?.error && <p role="alert" className="mt-2 text-sm text-red-700 dark:text-red-400">{state.error}</p>}
    </form>
  );
}
