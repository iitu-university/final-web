"use client";

import { useRef, useState } from "react";
import { CourseCard } from "@/components/CourseCard";
import { Button } from "@/components/ui/button";
import { catalogPageSize, levelLabels, readCatalog, type CatalogPage } from "@/lib/courses";

type Filters = { level: string; elective: string; sort: string };
const defaults: Filters = { level: "", elective: "", sort: "popular" };
const selectStyle = "w-full rounded-md border bg-[var(--background)] px-3 py-2";

export function Catalog({ initial }: { initial: CatalogPage }) {
  const [filters, setFilters] = useState(defaults);
  const [data, setData] = useState(initial);
  const [page, setPage] = useState(1);
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const requestId = useRef(0);

  async function load(nextFilters: Filters, nextPage: number) {
    const current = ++requestId.current;
    setPending(true);
    setFailed(false);
    const query = new URLSearchParams({ sort: nextFilters.sort, page: String(nextPage), page_size: String(catalogPageSize) });
    if (nextFilters.level) query.set("level", nextFilters.level);
    if (nextFilters.elective) query.set("is_elective", nextFilters.elective);
    try {
      const origin = process.env.NEXT_PUBLIC_API_URL;
      if (!origin) throw new Error("Set NEXT_PUBLIC_API_URL");
      const catalog = await readCatalog(await fetch(`${origin}/courses?${query}`));
      if (requestId.current === current) {
        setData(catalog);
        setPage(nextPage);
      }
    } catch {
      if (requestId.current === current) setFailed(true);
    } finally {
      if (requestId.current === current) setPending(false);
    }
  }

  function update(key: keyof Filters, value: string) {
    const next = { ...filters, [key]: value };
    setFilters(next);
    void load(next, 1);
  }

  const pageCount = Math.max(1, Math.ceil(data.total / catalogPageSize));
  return (
    <>
      <div className="mb-6 grid gap-4 rounded-xl border bg-[var(--card)] p-4 sm:grid-cols-3">
        <label className="grid gap-1.5 text-sm font-medium">
          Level
          <select className={selectStyle} value={filters.level} onChange={(event) => update("level", event.target.value)}>
            <option value="">All levels</option>
            {Object.entries(levelLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="grid gap-1.5 text-sm font-medium">
          Course type
          <select className={selectStyle} value={filters.elective} onChange={(event) => update("elective", event.target.value)}>
            <option value="">All courses</option>
            <option value="true">Electives</option>
            <option value="false">Required</option>
          </select>
        </label>
        <label className="grid gap-1.5 text-sm font-medium">
          Sort by
          <select className={selectStyle} value={filters.sort} onChange={(event) => update("sort", event.target.value)}>
            <option value="popular">Popularity</option>
            <option value="title">Title</option>
          </select>
        </label>
      </div>
      <p className="mb-4 text-sm text-[var(--muted-foreground)]" role="status">
        {pending ? "Loading courses…" : failed ? "" : `Courses found: ${data.total}`}
      </p>
      {failed ? (
        <div role="alert">
          <p>Could not load courses.</p>
          <Button className="mt-3" variant="outline" onClick={() => load(filters, 1)}>Try again</Button>
        </div>
      ) : (
        <div aria-busy={pending}>
          {data.courses.length ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {data.courses.map((course) => <CourseCard key={course.id} {...course} />)}
            </div>
          ) : (
            <p>No matching courses. Try changing the filters.</p>
          )}
          {pageCount > 1 && (
            <nav aria-label="Catalog pages" className="mt-6 flex flex-wrap items-center gap-3">
              <Button variant="outline" disabled={pending || page === 1} onClick={() => load(filters, page - 1)}>Previous</Button>
              <span aria-live="polite" className="text-sm">{page} of {pageCount}</span>
              <Button variant="outline" disabled={pending || page === pageCount} onClick={() => load(filters, page + 1)}>Next</Button>
            </nav>
          )}
        </div>
      )}
    </>
  );
}
