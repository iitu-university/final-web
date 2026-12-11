export default function AboutPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <section className="surface p-6 sm:p-10">
        <h1 className="text-4xl font-bold tracking-tight">
          About the course catalog
        </h1>
        <p className="mt-4 leading-7 text-[var(--muted-foreground)]">
          The catalog lists courses in web development, databases, and design.
          You can filter courses by level and type, and check the topics and
          credits on each course page.
        </p>
        <p className="mt-3 leading-7 text-[var(--muted-foreground)]">
          Sign in to enroll in a course or manage your enrollments under My
          courses.
        </p>
      </section>
    </main>
  );
}
