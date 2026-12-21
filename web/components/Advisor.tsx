"use client";

import Link from "next/link";
import { useActionState, useState } from "react";
import { consult, type Task, type Result } from "@/app/assistant/actions";
import { Button } from "@/components/ui/button";

const modes = {
  search: {
    name: "Search",
    label: "What would you like to learn?",
    example: "Containerization",
    button: "Search courses",
    empty: "No matches. Try a different subject.",
  },
  recommend: {
    name: "Recommendations",
    label: "What are you interested in?",
    example: "I want to build web applications and work with databases.",
    button: "Recommend courses",
    empty: "No new courses to recommend. Check My courses.",
  },
  ask: {
    name: "Ask a question",
    label: "Your question about the catalog",
    example: "Which course covers PostgreSQL indexes?",
    button: "Ask",
    empty: "No sources found.",
  },
};

export function Advisor() {
  const [task, setTask] = useState<Task>("search");
  return (
    <section className="surface mt-7 p-4 sm:p-7">
      <div
        role="group"
        aria-label="Assistant task"
        className="flex flex-wrap gap-1 border-b pb-4"
      >
        {(Object.keys(modes) as Task[]).map((key) => (
          <Button
            key={key}
            variant={key === task ? "default" : "ghost"}
            aria-pressed={key === task}
            onClick={() => setTask(key)}
          >
            {modes[key].name}
          </Button>
        ))}
      </div>
      <RequestForm task={task} key={task} />
    </section>
  );
}

function RequestForm({ task }: { task: Task }) {
  const mode = modes[task];
  const [state, submit, pending] = useActionState<Result, FormData>(
    consult.bind(null, task),
    { input: "" },
  );
  const field = {
    id: "question",
    name: "input",
    className: "field w-full",
    defaultValue: state.input,
    placeholder: mode.example,
    required: true,
    autoComplete: "off",
    "aria-invalid": Boolean(state.error),
  };
  return (
    <>
      <form action={submit} className="mt-6 space-y-3" aria-busy={pending}>
        <label className="block font-semibold" htmlFor="question">
          {mode.label}
        </label>
        {task === "search" ? (
          <input {...field} minLength={2} maxLength={200} type="search" />
        ) : (
          <textarea {...field} minLength={3} maxLength={500} rows={3} />
        )}
        {state.error && (
          <p role="alert" className="text-sm text-red-700 dark:text-red-400">
            {state.error}
          </p>
        )}
        <Button type="submit" disabled={pending} className="gap-2">
          {pending && (
            <span
              aria-hidden
              className="size-4 animate-spin rounded-full border-2 border-white/50 border-t-white"
            />
          )}
          {pending ? "Working…" : mode.button}
        </Button>
      </form>
      <div aria-live="polite">
        {!pending && state.items && (
          <div className="mt-6 border-t pt-5">
            {state.answer && (
              <p className="whitespace-pre-wrap leading-7">{state.answer}</p>
            )}
            {state.items.length === 0 ? (
              !state.answer && <p>{mode.empty}</p>
            ) : (
              <>
                <h2 className="mt-3 text-lg font-semibold">
                  {task === "ask"
                    ? "Sources"
                    : task === "recommend"
                      ? "Suggested courses"
                      : "Search results"}
                </h2>
                <ul className="divide-y">
                  {state.items.map((item) => (
                    <li key={item.courseId} className="py-4">
                      <Link
                        className="text-link"
                        href={`/courses/${item.courseId}`}
                      >
                        {item.title} <span aria-hidden>→</span>
                      </Link>
                      {item.reason && (
                        <p className="mt-1 text-sm leading-6 text-[var(--muted-foreground)]">
                          {item.reason}
                        </p>
                      )}
                    </li>
                  ))}
                </ul>
              </>
            )}
            {task === "search" &&
            state.page &&
            state.pages &&
            state.pages > 1 ? (
              <form
                action={submit}
                className="mt-4 flex flex-wrap items-center gap-3"
                aria-label="Search pages"
              >
                <input type="hidden" name="input" value={state.input} />
                {state.page > 1 && (
                  <Button
                    name="page"
                    value={state.page - 1}
                    variant="outline"
                    disabled={pending}
                  >
                    Previous
                  </Button>
                )}
                <span>
                  Page {state.page} of {state.pages}
                </span>
                {state.page < state.pages && (
                  <Button
                    name="page"
                    value={state.page + 1}
                    variant="outline"
                    disabled={pending}
                  >
                    Next
                  </Button>
                )}
              </form>
            ) : null}
            {state.mode === "mock" && (
              <p className="text-xs text-[var(--muted-foreground)]">
                Local demo mode
              </p>
            )}
          </div>
        )}
      </div>
    </>
  );
}
