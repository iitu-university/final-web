"use client";

import { useActionState, useId, useState } from "react";
import type { FormEvent } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";

type Field = {
  name: string;
  label: string;
  type?: "number" | "textarea" | "select" | "checkbox";
  options?: string[];
  required?: boolean;
  min?: number;
  max?: number;
  minLength?: number;
  maxLength?: number;
  pattern?: string;
  hint?: string;
  readOnly?: boolean;
};
type State = { error: string; fields?: Record<string, string> } | undefined;

export function Editor({
  title,
  fields,
  initial,
  save,
  exitHref,
  lesson = false,
}: {
  title: string;
  fields: Field[];
  initial: Record<string, string | boolean>;
  save: (state: State, data: FormData) => Promise<State>;
  exitHref?: string;
  lesson?: boolean;
}) {
  const id = useId();
  const [values, setValues] = useState(initial);
  const [durationError, setDurationError] = useState("");
  const [state, action, pending] = useActionState(save, undefined);
  const inputClass = "field w-full disabled:opacity-60";
  function validate(event: FormEvent<HTMLFormElement>) {
    if (!lesson) return;
    const duration = Number(values.minutes) * 60 + Number(values.seconds);
    if (duration < 1 || duration > 21600) {
      event.preventDefault();
      setDurationError("Enter a duration from 1 second to 360 minutes.");
      event.currentTarget
        .querySelector<HTMLInputElement>('input[name="seconds"]')
        ?.focus();
    }
  }

  return (
    <section className="surface p-5 sm:p-6" id="editor" aria-labelledby={id}>
      <h2 id={id} className="text-xl font-semibold">
        {title}
      </h2>
      <form action={action} onSubmit={validate} className="mt-4 grid gap-4">
        <fieldset
          disabled={pending}
          className="grid min-w-0 gap-4 sm:grid-cols-2"
        >
          {fields.map((field) => {
            const { name, label, type } = field;
            const fieldId = `${id}-${name}`;
            const error =
              name === "seconds" && durationError
                ? durationError
                : (state?.fields?.[name] ??
                  (name === "seconds"
                    ? state?.fields?.durationSeconds
                    : undefined));
            const description = error || field.hint;
            const common = {
              id: fieldId,
              name,
              required: field.required,
              "aria-invalid": Boolean(error),
              "aria-describedby": description
                ? `${fieldId}-message`
                : undefined,
              className: inputClass,
            };
            const update = (value: string | boolean) => {
              if (name === "minutes" || name === "seconds")
                setDurationError("");
              setValues((current) => ({ ...current, [name]: value }));
            };
            return (
              <div
                key={name}
                className={
                  type === "textarea"
                    ? "grid gap-1.5 sm:col-span-2"
                    : "grid gap-1.5"
                }
              >
                {type === "checkbox" ? (
                  <label
                    htmlFor={fieldId}
                    className="flex items-center gap-2 text-sm font-semibold"
                  >
                    <input
                      {...common}
                      type="checkbox"
                      className="size-4 accent-brand"
                      checked={Boolean(values[name])}
                      onChange={(event) => update(event.target.checked)}
                    />
                    {label}
                  </label>
                ) : (
                  <>
                    <label htmlFor={fieldId} className="text-sm font-semibold">
                      {label}
                    </label>
                    {type === "textarea" ? (
                      <textarea
                        {...common}
                        rows={4}
                        maxLength={field.maxLength}
                        value={String(values[name] ?? "")}
                        onChange={(event) => update(event.target.value)}
                      />
                    ) : type === "select" ? (
                      <select
                        {...common}
                        value={String(values[name] ?? "")}
                        onChange={(event) => update(event.target.value)}
                      >
                        {field.options?.map((option) => (
                          <option key={option} value={option}>
                            {option}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input
                        {...common}
                        type={type ?? "text"}
                        min={field.min}
                        max={field.max}
                        minLength={field.minLength}
                        maxLength={field.maxLength}
                        pattern={field.pattern}
                        readOnly={field.readOnly}
                        value={String(values[name] ?? "")}
                        onChange={(event) => update(event.target.value)}
                      />
                    )}
                  </>
                )}
                {description && (
                  <p
                    id={`${fieldId}-message`}
                    role={error ? "alert" : undefined}
                    className={
                      error
                        ? "text-sm text-red-700 dark:text-red-400"
                        : "text-sm text-[var(--muted-foreground)]"
                    }
                  >
                    {description}
                  </p>
                )}
              </div>
            );
          })}
        </fieldset>
        {state?.error && (
          <p role="alert" className="text-sm text-red-700 dark:text-red-400">
            {state.error}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={pending}>
            {pending ? "Saving…" : title}
          </Button>
          {exitHref && (
            <Link href={exitHref} className="text-sm font-semibold underline">
              Cancel edit
            </Link>
          )}
        </div>
      </form>
    </section>
  );
}
