import Link from "next/link";

export default function MissingLesson() {
  return (
    <main className="mx-auto max-w-3xl space-y-4 px-4 py-12">
      <h1 className="text-3xl font-bold">Lesson not found</h1>
      <Link className="text-link block" href="/courses">
        Back to catalog
      </Link>
    </main>
  );
}
