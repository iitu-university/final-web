"use client";

import { useActionState, useId, useRef } from "react";
import { Button } from "@/components/ui/button";

export function DeleteButton({
  label,
  description,
  remove,
}: {
  label: string;
  description: string;
  remove: () => Promise<{ error: string } | undefined>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const keep = useRef<HTMLButtonElement>(null);
  const id = useId();
  const [error, action, pending] = useActionState(async () => {
    const result = await remove();
    if (!result) dialog.current?.close();
    return result?.error ?? null;
  }, null);

  return (
    <>
      <Button
        type="button"
        variant="outline"
        size="sm"
        aria-haspopup="dialog"
        aria-label={label}
        onClick={() => {
          dialog.current?.showModal();
          keep.current?.focus();
        }}
      >
        Delete
      </Button>
      <dialog
        ref={dialog}
        aria-labelledby={id}
        aria-describedby={`${id}-detail`}
        onCancel={(event) => {
          if (pending) event.preventDefault();
        }}
        className="surface m-auto w-[calc(100%-2rem)] max-w-md p-6 whitespace-normal text-[var(--foreground)] backdrop:bg-black/60"
      >
        <h2 id={id} className="text-xl font-semibold break-words">
          {label}?
        </h2>
        <p
          id={`${id}-detail`}
          className="mt-2 text-sm leading-6 text-[var(--muted-foreground)]"
        >
          {description}
        </p>
        {error && (
          <p
            role="alert"
            className="mt-3 text-sm text-red-700 dark:text-red-400"
          >
            {error}
          </p>
        )}
        <form action={action} className="mt-5 flex flex-wrap justify-end gap-2">
          <Button
            ref={keep}
            type="button"
            variant="outline"
            disabled={pending}
            onClick={() => dialog.current?.close()}
          >
            Keep
          </Button>
          <Button type="submit" variant="destructive" disabled={pending}>
            {pending ? "Deleting…" : "Delete"}
          </Button>
        </form>
      </dialog>
    </>
  );
}
