import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import type { Progress } from "@/lib/lessons";

export function ProgressSummary({
  courseId,
  progress,
  inLibrary = false,
}: {
  courseId: string;
  progress: Progress;
  inLibrary?: boolean;
}) {
  const { completedLessons, totalLessons, percent, nextLessonId } = progress;
  const path = `/courses/${courseId}`;
  return (
    <div className="space-y-3">
      <div className="flex justify-between gap-2 text-sm">
        <span>
          {completedLessons} of {totalLessons} completed
        </span>
        <strong className="tabular-nums text-[var(--accent-text)]">
          {percent}%
        </strong>
      </div>
      <progress
        className="progress-track"
        aria-label="Course progress"
        value={percent}
        max={100}
      />
      {nextLessonId ? (
        <Link
          href={`${path}/lessons/${nextLessonId}`}
          className={buttonVariants({ className: "w-full" })}
        >
          {inLibrary || completedLessons ? "Continue" : "Start"}{" "}
          <span className="ml-2" aria-hidden>
            →
          </span>
        </Link>
      ) : (
        <p className="text-sm text-[var(--muted-foreground)]">
          {totalLessons ? "Course completed." : "No published lessons yet."}
          {inLibrary && (
            <Link href={path} className="text-link ml-2">
              View course
            </Link>
          )}
        </p>
      )}
    </div>
  );
}
