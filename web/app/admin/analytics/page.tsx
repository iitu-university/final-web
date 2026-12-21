import { Pagination, pageNumber, pageSize } from "@/components/Pagination";
import Link from "next/link";
import { AccessDenied } from "@/components/admin/AccessDenied";
import { getAdminSession } from "@/lib/admin";
import { apiFetch, authorized } from "@/lib/api";

type Count = { label: string; count: number };
type Analytics = {
  byDay: Count[];
  byCourse: Count[];
  mostLiked: Count[];
  mostCompleted: Count[];
};

function Ranking({ title, items }: { title: string; items: Count[] }) {
  const max = Math.max(1, ...items.map((row) => row.count));
  return (
    <section className="surface min-w-0 p-5">
      <h2 className="text-lg font-semibold">{title}</h2>
      {!items.length ? (
        <p className="mt-4 text-sm">No published data yet.</p>
      ) : (
        <ol className="mt-4 space-y-4">
          {items.map(({ label, count }, index) => (
            <li key={index}>
              <div className="mb-2 flex justify-between gap-3 text-sm">
                <span>{label}</span>
                <strong>{count}</strong>
              </div>
              <progress
                max={max}
                value={count}
                className="progress-track"
                aria-label={label}
              />
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function sumCounts(items: Count[]) {
  return items.reduce((sum, item) => sum + item.count, 0);
}

function Stat({
  label,
  value,
  detail,
}: {
  label: string;
  value: number | string;
  detail?: string;
}) {
  return (
    <div className="surface p-4">
      <dt className="text-sm text-[var(--muted-foreground)]">{label}</dt>
      <dd className="mt-2 text-2xl font-semibold tabular-nums">
        {value}
        {detail && (
          <span className="ml-2 text-sm font-normal text-[var(--muted-foreground)]">
            {detail}
          </span>
        )}
      </dd>
    </div>
  );
}

export default async function AnalyticsPage({
  searchParams,
}: {
  searchParams: Promise<{ page?: string }>;
}) {
  const page = pageNumber((await searchParams).page);
  const session = await getAdminSession("/admin/analytics");
  if (!session) return <AccessDenied />;
  const response = await apiFetch(
    `/admin/analytics?page=${page}&page_size=${pageSize}`,
    {
      headers: authorized(session.token),
    },
  );
  if (!response.ok) throw new Error("Analytics unavailable");
  const { byDay, byCourse, mostLiked, mostCompleted }: Analytics =
    await response.json();
  const max = Math.max(1, ...byDay.map((day) => day.count));
  const total = sumCounts(byDay);
  const lastWeek = sumCounts(byDay.slice(-7));
  const busiest = byDay.reduce<Count | undefined>(
    (best, day) => (day.count > (best?.count ?? 0) ? day : best),
    undefined,
  );
  return (
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <Link className="text-link text-sm" href="/admin/courses">
        Manage courses
      </Link>
      <h1 className="mt-3 text-3xl font-bold tracking-tight">
        Learning analytics
      </h1>
      <section className="surface mt-6 p-5 sm:p-7">
        <h2 className="text-xl font-semibold">Daily enrollments</h2>
        <p className="mt-1 text-sm text-[var(--muted-foreground)]">
          Last 30 days · UTC
        </p>
        <dl className="mt-5 grid gap-3 sm:grid-cols-3">
          <Stat label="Total · 30 days" value={total} />
          <Stat label="Last 7 days" value={lastWeek} />
          <Stat
            label="Busiest day"
            value={busiest ? busiest.count : "—"}
            detail={busiest?.label}
          />
        </dl>
        <svg
          viewBox="0 0 600 110"
          className="mt-5 w-full text-[var(--accent-text)]"
          role="img"
          aria-label="Enrollments per day. Counts are listed below."
        >
          {byDay.map(({ label, count }, i) => (
            <g key={label}>
              <title>{`${label} · ${count} enrollments`}</title>
              <rect
                x={i * 20 + 2}
                y="5"
                width="15"
                height="100"
                rx="3"
                fill="currentColor"
                opacity=".09"
              />
              <rect
                x={i * 20 + 2}
                y={105 - (count / max) * 100}
                width="15"
                height={(count / max) * 100}
                rx="3"
                fill="currentColor"
              />
            </g>
          ))}
        </svg>
        <div className="mt-1 flex justify-between text-xs tabular-nums">
          <span>{byDay[0]?.label}</span>
          <span>{byDay.at(-1)?.label}</span>
        </div>
        <details className="mt-4 text-sm">
          <summary className="text-link cursor-pointer">Daily counts</summary>
          <dl className="mt-3 grid gap-x-6 gap-y-1 sm:grid-cols-3">
            {byDay.map((day) => (
              <div
                key={day.label}
                className="flex justify-between border-b py-1"
              >
                <dt>{day.label}</dt>
                <dd>{day.count}</dd>
              </div>
            ))}
          </dl>
        </details>
      </section>
      <div className="mt-5 grid items-start gap-5 md:grid-cols-2">
        <div className="min-w-0" id="by-course">
          <Ranking title="Enrollments by course · 30 days" items={byCourse} />
          <Pagination
            path="/admin/analytics"
            anchor="#by-course"
            label="Courses in analytics"
            page={page}
            total={Number(response.headers.get("X-Total-Count"))}
          />
        </div>
        <div className="space-y-5">
          <Ranking title="Most liked courses · all time" items={mostLiked} />
          <Ranking
            title="Most completed lessons · all time"
            items={mostCompleted}
          />
        </div>
      </div>
    </main>
  );
}
