"use client";

import { useRef, useState } from "react";
import { CourseCard } from "@/components/CourseCard";
import { Button } from "@/components/ui/button";
import {
  catalogPageSize,
  readCatalog,
  levelLabels,
  type CatalogPage,
  type CourseLike,
} from "@/lib/courses";

type Filters = { level: string; elective: string; sort: string };
const defaults: Filters = { level: "", elective: "", sort: "popular" };
const selectStyle = "field w-full";

export function Catalog({
  initial,
  signedIn,
}: {
  initial: CatalogPage;
  signedIn: boolean;
}) {
  const [filters, setFilters] = useState(defaults);
  const [data, setData] = useState(initial);
  const [page, setPage] = useState(1);
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  const requestId = useRef(0);
  const requestedPage = useRef(1);
  const likesDuringLoad = useRef(new Map<string, CourseLike>());

  async function load(nextFilters: Filters, nextPage: number) {
    const current = ++requestId.current;
    requestedPage.current = nextPage;
    likesDuringLoad.current.clear();
    setPending(true);
    setFailed(false);
    const query = new URLSearchParams({
      sort: nextFilters.sort,
      page: String(nextPage),
      page_size: String(catalogPageSize),
    });
    if (nextFilters.level) query.set("level", nextFilters.level);
    if (nextFilters.elective) query.set("is_elective", nextFilters.elective);
    try {
      const response = signedIn
        ? await fetch(`/api/catalog?${query}`)
        : await fetch(`${process.env.NEXT_PUBLIC_API_URL}/courses?${query}`, {
            credentials: "omit",
            cache: "no-store",
          });
      if (!response.ok) throw new Error("Could not load courses");
      const catalog: CatalogPage = signedIn
        ? await response.json()
        : await readCatalog(response);
      if (requestId.current === current) {
        setData({
          ...catalog,
          courses: catalog.courses.map((course) => ({
            ...course,
            ...likesDuringLoad.current.get(course.id),
          })),
        });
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

  function updateLike(id: string, like: CourseLike) {
    likesDuringLoad.current.set(id, like);
    setData((current) => ({
      ...current,
      courses: current.courses.map((course) =>
        course.id === id ? { ...course, ...like } : course,
      ),
    }));
  }

  const pageCount = Math.max(1, Math.ceil(data.total / catalogPageSize));
  return (
    <>
      <div className="surface mb-6 grid gap-4 p-5 sm:grid-cols-3">
        <label className="grid gap-1.5 text-sm font-medium">
          Level
          <select
            className={selectStyle}
            value={filters.level}
            onChange={(event) => update("level", event.target.value)}
          >
            <option value="">All levels</option>
            {Object.entries(levelLabels).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1.5 text-sm font-medium">
          Course type
          <select
            className={selectStyle}
            value={filters.elective}
            onChange={(event) => update("elective", event.target.value)}
          >
            <option value="">All courses</option>
            <option value="true">Electives</option>
            <option value="false">Required</option>
          </select>
        </label>
        <label className="grid gap-1.5 text-sm font-medium">
          Sort by
          <select
            className={selectStyle}
            value={filters.sort}
            onChange={(event) => update("sort", event.target.value)}
          >
            <option value="popular">Popularity</option>
            <option value="title">Title</option>
          </select>
        </label>
      </div>
      <p className="mb-4 text-sm text-[var(--muted-foreground)]" role="status">
        {pending
          ? "Loading courses…"
          : failed
            ? ""
            : `Courses found: ${data.total}`}
      </p>
      {failed ? (
        <div role="alert">
          <p>Could not load courses.</p>
          <Button
            className="mt-3"
            variant="outline"
            onClick={() => load(filters, requestedPage.current)}
          >
            Try again
          </Button>
        </div>
      ) : (
        <div aria-busy={pending}>
          {data.courses.length ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {data.courses.map((course) => (
                <CourseCard
                  key={course.id}
                  course={course}
                  signedIn={signedIn}
                  onLikeChange={(like) => updateLike(course.id, like)}
                />
              ))}
            </div>
          ) : (
            <div>
              <p>No matching courses. Try changing the filters.</p>
              {(filters.level || filters.elective) && (
                <Button
                  className="mt-3"
                  variant="outline"
                  onClick={() => {
                    setFilters(defaults);
                    void load(defaults, 1);
                  }}
                >
                  Clear filters
                </Button>
              )}
            </div>
          )}
          {pageCount > 1 && (
            <nav
              aria-label="Catalog pages"
              className="mt-6 flex flex-wrap items-center gap-3"
            >
              <Button
                variant="outline"
                disabled={pending || page === 1}
                onClick={() => load(filters, page - 1)}
              >
                Previous
              </Button>
              <span aria-live="polite" className="text-sm">
                {page} of {pageCount}
              </span>
              <Button
                variant="outline"
                disabled={pending || page === pageCount}
                onClick={() => load(filters, page + 1)}
              >
                Next
              </Button>
            </nav>
          )}
        </div>
      )}
    </>
  );
}
