"use client";

import { Button } from "@/components/ui/button";

export default function AppError({ retry }: { retry: () => void }) {
  return (
    <main className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <h1 className="text-3xl font-bold" role="alert">
        Could not load the data
      </h1>
      <p className="mt-4 text-[var(--muted-foreground)]">
        The service is temporarily unavailable. Please try again.
      </p>
      <Button className="mt-6" variant="outline" onClick={retry}>
        Try again
      </Button>
    </main>
  );
}
