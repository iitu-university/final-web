import { Pagination, pageNumber, pageSize } from "@/components/Pagination";
import { LogoutForm } from "@/components/LogoutForm";
import Link from "next/link";
import { apiFetch, authorized } from "@/lib/api";
import { verifySession } from "@/lib/dal";

export default async function AccountPage({
  searchParams,
}: {
  searchParams: Promise<{ page?: string }>;
}) {
  const page = pageNumber((await searchParams).page);
  const { user, token } = await verifySession("/account");
  const headers = authorized(token);

  if (user.role === "admin") {
    const [coursesResponse, enrollmentsResponse] = await Promise.all([
      apiFetch("/courses?page_size=1"),
      apiFetch(`/enrollments?page=${page}&page_size=${pageSize}`, { headers }),
    ]);
    for (const response of [coursesResponse, enrollmentsResponse]) {
      if (!response.ok) throw new Error(`API error: ${response.status}`);
    }
    const courseCount = Number(coursesResponse.headers.get("X-Total-Count"));
    const total = Number(enrollmentsResponse.headers.get("X-Total-Count"));
    const enrollments: {
      id: number;
      courseTitle: string;
      studentName: string;
    }[] = await enrollmentsResponse.json();

    return (
      <AccountLayout email={user.email} role="admin">
        <section aria-labelledby="admin-dashboard" className="mt-8">
          <h2 id="admin-dashboard" className="text-xl font-semibold">
            Administration
          </h2>
          <Link
            href="/admin/courses"
            className="mt-2 inline-block text-sm font-semibold text-[var(--accent-text)] hover:underline"
          >
            Manage courses
          </Link>
          <Link
            href="/admin/analytics"
            className="ml-5 inline-block text-sm font-semibold text-[var(--accent-text)] hover:underline"
          >
            View analytics
          </Link>
          <dl className="mt-4 grid gap-3 sm:grid-cols-2">
            <Summary label="Courses" value={courseCount} />
            <Summary label="Enrollments" value={total} />
          </dl>
          <h3 className="mt-8 text-lg font-semibold">Student enrollments</h3>
          {!enrollments.length && (
            <p className="mt-3">There are no enrollments yet.</p>
          )}
          <ul className="mt-3 divide-y surface px-4">
            {enrollments.map((enrollment) => (
              <li
                key={enrollment.id}
                className="flex flex-wrap justify-between gap-x-4 gap-y-1 py-3 text-sm"
              >
                <span>{enrollment.studentName}</span>
                <span className="text-[var(--muted-foreground)]">
                  {enrollment.courseTitle}
                </span>
              </li>
            ))}
          </ul>
          <Pagination
            path="/account"
            label="Enrollment pages"
            total={total}
            page={page}
          />
        </section>
        <LogoutForm />
      </AccountLayout>
    );
  }

  if (user.studentId === null)
    throw new Error("Student account has no linked profile.");
  const response = await apiFetch(`/students/${user.studentId}`, { headers });
  if (!response.ok) throw new Error(`API error: ${response.status}`);
  const student = (await response.json()) as {
    id: number;
    name: string;
    email: string;
  };

  return (
    <AccountLayout email={user.email} role="student">
      <section aria-labelledby="student-profile" className="mt-8 surface p-5">
        <h2 id="student-profile" className="text-xl font-semibold">
          Student profile
        </h2>
        <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-5 gap-y-2 text-sm">
          <dt className="font-medium">Name</dt>
          <dd>{student.name}</dd>
          <dt className="font-medium">Student ID</dt>
          <dd>{student.id}</dd>
          <dt className="font-medium">Profile email</dt>
          <dd className="break-all">{student.email}</dd>
        </dl>
        <Link
          href="/my-courses"
          className="mt-5 inline-flex text-sm font-semibold text-brand hover:underline"
        >
          My courses
        </Link>
      </section>
      <LogoutForm />
    </AccountLayout>
  );
}

function AccountLayout({
  email,
  role,
  children,
}: {
  email: string;
  role: "student" | "admin";
  children: React.ReactNode;
}) {
  return (
    <main className="mx-auto max-w-2xl px-4 py-14 sm:px-6">
      <h1 className="text-3xl font-bold tracking-tight">Account</h1>
      <dl className="mt-6 grid grid-cols-[auto_1fr] gap-x-5 gap-y-2 surface p-5 text-sm">
        <dt className="font-medium">E-mail</dt>
        <dd className="break-all">{email}</dd>
        <dt className="font-medium">Role</dt>
        <dd>{role === "admin" ? "Administrator" : "Student"}</dd>
      </dl>
      {children}
    </main>
  );
}

function Summary({ label, value }: { label: string; value: number }) {
  return (
    <div className="surface p-4">
      <dt className="text-sm text-[var(--muted-foreground)]">{label}</dt>
      <dd className="mt-2 text-2xl font-semibold tabular-nums">{value}</dd>
    </div>
  );
}
