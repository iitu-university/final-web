"use client";

import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { cancel, enroll } from "@/app/courses/[id]/actions";

export function EnrollForm({ courseId, isAdmin }: { courseId: string; isAdmin: boolean }) {
  const [state, action, pending] = useActionState(enroll.bind(null, courseId), undefined);
  return (
    <form action={action} className="grid max-w-sm justify-items-start gap-3">
      {isAdmin && (
        <label className="grid gap-1.5 text-sm font-medium">
          ID студента
          <input name="studentId" type="number" min="1" required
            className="rounded-md border bg-[var(--background)] px-3 py-2" />
        </label>
      )}
      <Button type="submit" disabled={pending}>{pending ? "Записываем…" : "Записаться"}</Button>
      {state && !state.error && <p role="status">Студент записан на курс.</p>}
      {state?.error && <p role="alert" className="text-sm text-red-700 dark:text-red-400">{state.error}</p>}
    </form>
  );
}

export function CancelEnrollment({ id, courseId, onCoursePage = false }: {
  id: number; courseId: string; onCoursePage?: boolean;
}) {
  const [state, action, pending] = useActionState(cancel.bind(null, id, courseId, onCoursePage), undefined);
  return (
    <form action={action} onSubmit={(event) => {
      if (!window.confirm("Отменить запись на этот курс?")) event.preventDefault();
    }}>
      <Button type="submit" variant="outline" disabled={pending}>
        {pending ? "Отменяем…" : "Отменить запись"}
      </Button>
      {state?.error && <p role="alert" className="mt-2 text-sm text-red-700 dark:text-red-400">{state.error}</p>}
    </form>
  );
}
