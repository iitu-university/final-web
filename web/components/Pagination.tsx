import Link from "next/link";
import { redirect } from "next/navigation";

export const pageSize = 20;

export function pageNumber(value?: string) {
  return value && /^[1-9]\d{0,7}$/.test(value) ? Number(value) : 1;
}

type Props = {
  path: string;
  label: string;
  page: number;
  total: number;
  size?: number;
  param?: string;
  keep?: Record<string, string>;
  anchor?: string;
};

export function Pagination({
  path,
  label,
  page,
  total,
  size = pageSize,
  param = "page",
  keep,
  anchor = "",
}: Props) {
  const pages = Math.max(1, Math.ceil(total / size));
  function href(n: number) {
    const params = new URLSearchParams(keep);
    if (n > 1) params.set(param, String(n));
    return path + (params.size ? "?" + params.toString() : "") + anchor;
  }
  // Removing the final item of a page can reduce the page count.
  if (page > pages) redirect(href(pages));
  if (pages === 1) return null;
  return (
    <nav
      aria-label={label}
      className="mt-4 flex flex-wrap items-center gap-4 text-sm font-semibold"
    >
      {page > 1 && (
        <Link className="text-link" href={href(page - 1)}>
          Previous
        </Link>
      )}
      <span aria-current="page">
        Page {page} of {pages}
      </span>
      {page < pages && (
        <Link className="text-link" href={href(page + 1)}>
          Next
        </Link>
      )}
    </nav>
  );
}
