"use client";

import { useActionState, useId, useRef } from "react";
import { Button } from "@/components/ui/button";
import { cancel, enroll } from "@/app/courses/[id]/actions";

export function EnrollForm({
  courseId,
  isAdmin,
}: {
  courseId: string;
  isAdmin: boolean;
}) {
  const [state, action, pending] = useActionState(
    enroll.bind(null, courseId),
    undefined,
  );
  return (
    <form action={action} className="grid max-w-sm justify-items-start gap-3">
      {isAdmin && (
        <label className="grid gap-1.5 text-sm font-medium">
          Student ID
          <input
            name="studentId"
            type="number"
            min="1"
            required
            className="field w-full"
          />
        </label>
      )}
      <Button type="submit" className="gap-2" disabled={pending}>
        <span aria-hidden="true" className="text-lg leading-none">
          +
        </span>
        {pending ? "Enrolling…" : "Enroll"}
      </Button>
      {state && !state.error && <p role="status">The student is enrolled.</p>}
      {state?.error && (
        <p role="alert" className="text-sm text-red-700 dark:text-red-400">
          {state.error}
        </p>
      )}
    </form>
  );
}

export function CancelEnrollment({
  id,
  courseId,
  onCoursePage = false,
}: {
  id: number;
  courseId: string;
  onCoursePage?: boolean;
}) {
  const [state, action, pending] = useActionState(
    cancel.bind(null, id, courseId, onCoursePage),
    undefined,
  );
  const dialog = useRef<HTMLDialogElement>(null);
  const keepButton = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const descriptionId = useId();

  function openConfirmation() {
    dialog.current?.showModal();
    keepButton.current?.focus();
  }

  return (
    <div>
      <Button
        type="button"
        variant="outline"
        aria-haspopup="dialog"
        disabled={pending}
        onClick={openConfirmation}
      >
        {pending ? "Canceling…" : "Cancel enrollment"}
      </Button>
      {state?.error && (
        <p role="alert" className="mt-2 text-sm text-red-700 dark:text-red-400">
          {state.error}
        </p>
      )}
      <dialog
        ref={dialog}
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        className="surface m-auto w-[calc(100%-2rem)] max-w-md p-6 text-[var(--foreground)] backdrop:bg-black/60"
      >
        <h2 id={titleId} className="text-xl font-semibold tracking-tight">
          Cancel enrollment?
        </h2>
        <p
          id={descriptionId}
          className="mt-2 leading-6 text-[var(--muted-foreground)]"
        >
          This course will be removed from My courses. You can enroll again
          later.
        </p>
        <form
          action={action}
          onSubmit={() => dialog.current?.close()}
          className="mt-6 flex flex-wrap justify-end gap-2"
        >
          <Button
            ref={keepButton}
            type="button"
            variant="outline"
            onClick={() => dialog.current?.close()}
          >
            Keep enrollment
          </Button>
          <Button type="submit" variant="destructive" disabled={pending}>
            Cancel enrollment
          </Button>
        </form>
      </dialog>
    </div>
  );
}
