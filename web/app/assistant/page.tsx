import { verifySession } from "@/lib/dal";
import { Advisor } from "@/components/Advisor";

export default async function AssistantPage() {
  await verifySession("/assistant");
  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6 sm:py-14">
      <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
        Course assistant
      </h1>
      <p className="mt-3 leading-6 text-[var(--muted-foreground)]">
        Search by topic, get recommendations, or ask about a course in the
        catalog.
      </p>
      <Advisor />
    </main>
  );
}
