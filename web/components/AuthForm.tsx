"use client";

import Link from "next/link";
import { useActionState } from "react";
import { login, register } from "@/app/login/actions";
import { Button } from "@/components/ui/button";

const fieldClass = "field w-full";
const errorClass = "text-sm text-red-700 dark:text-red-400";
const passwordMinLength = 15;
const passwordMaxLength = 128;

export function AuthForm({
  mode,
  next,
  expired,
}: {
  mode: "login" | "register";
  next: string;
  expired?: boolean;
}) {
  const isRegister = mode === "register";
  const [state, action, pending] = useActionState(
    isRegister ? register : login,
    undefined,
  );
  const fields = state?.fields;
  return (
    <main className="mx-auto max-w-md px-4 py-14 sm:px-6">
      <div className="surface p-6 sm:p-8">
        <h1 className="text-3xl font-bold tracking-tight">
          {isRegister ? "Create an account" : "Log in"}
        </h1>
        {expired && (
          <p role="status" className="mt-4">
            Your session has expired. Log in to continue.
          </p>
        )}
        <form action={action} className="mt-6 grid gap-4">
          <input type="hidden" name="next" value={next} />
          {isRegister && (
            <div className="grid gap-1.5 text-sm">
              <label htmlFor="name" className="font-medium">
                Name
              </label>
              <input
                id="name"
                name="name"
                autoComplete="name"
                required
                minLength={2}
                maxLength={120}
                defaultValue={state?.name}
                aria-invalid={Boolean(fields?.name)}
                aria-describedby={fields?.name ? "name-error" : undefined}
                className={fieldClass}
              />
              {fields?.name && (
                <p id="name-error" role="alert" className={errorClass}>
                  {fields.name}
                </p>
              )}
            </div>
          )}
          <div className="grid gap-1.5 text-sm">
            <label htmlFor="email" className="font-medium">
              E-mail
            </label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              required
              maxLength={254}
              defaultValue={state?.email}
              aria-invalid={Boolean(fields?.email)}
              aria-describedby={fields?.email ? "email-error" : undefined}
              className={fieldClass}
            />
            {fields?.email && (
              <p id="email-error" role="alert" className={errorClass}>
                {fields.email}
              </p>
            )}
          </div>
          <div className="grid gap-1.5 text-sm">
            <label htmlFor="password" className="font-medium">
              Password
            </label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete={isRegister ? "new-password" : "current-password"}
              required
              minLength={isRegister ? passwordMinLength : undefined}
              maxLength={passwordMaxLength}
              aria-invalid={Boolean(fields?.password)}
              aria-describedby={
                fields?.password
                  ? "password-error"
                  : isRegister
                    ? "password-rule"
                    : undefined
              }
              className={fieldClass}
            />
            {isRegister && (
              <p id="password-rule" className="text-[var(--muted-foreground)]">
                Use {passwordMinLength} to {passwordMaxLength} characters.
              </p>
            )}
            {fields?.password && (
              <p id="password-error" role="alert" className={errorClass}>
                {fields.password}
              </p>
            )}
          </div>
          {state?.error && (
            <p role="alert" className={errorClass}>
              {state.error}
            </p>
          )}
          <Button type="submit" disabled={pending}>
            {pending
              ? "Please wait…"
              : isRegister
                ? "Create an account"
                : "Log in"}
          </Button>
        </form>
        <Link
          href={{
            pathname: isRegister ? "/login" : "/register",
            query: { next },
          }}
          className="mt-5 inline-block text-sm font-semibold underline"
        >
          {isRegister ? "Already have an account? Log in" : "Create an account"}
        </Link>
      </div>
    </main>
  );
}
