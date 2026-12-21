import { FavoriteButton } from "@/components/FavoriteButton";
import Link from "next/link";
import { GuestLikeButton, LikeButton } from "@/components/LikeButton";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { levelLabels, type CourseDetail, type CourseLike } from "@/lib/courses";
import { formatDuration } from "@/lib/lessons";
import { loginPath } from "@/lib/redirect";

export function CourseCard({
  course,
  signedIn,
  onLikeChange,
}: {
  course: CourseDetail;
  signedIn: boolean;
  onLikeChange: (like: CourseLike) => void;
}) {
  const {
    id,
    title,
    description,
    credits,
    likes,
    isElective,
    level,
    likedByMe,
    lessonCount,
    durationSeconds,
  } = course;
  return (
    <Card className="relative flex h-full flex-col transition-[border-color,box-shadow] hover:border-brand hover:shadow-md focus-within:border-brand">
      <CardHeader>
        <div className="mb-2 flex flex-wrap items-center gap-2 min-h-10">
          <Badge variant="secondary">{levelLabels[level]}</Badge>
          {isElective && <Badge variant="outline">Elective</Badge>}
          {course.isFavorite !== null && (
            <div className="ml-auto">
              <FavoriteButton
                compact
                saved={course.isFavorite}
                courseId={id}
                from="/courses"
              />
            </div>
          )}
        </div>
        <CardTitle className="leading-snug">
          <Link
            href={`/courses/${id}`}
            className="after:absolute after:inset-0 after:rounded-2xl hover:text-[var(--accent-text)]"
          >
            {title}
          </Link>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-1 flex-col justify-between gap-5">
        <p className="line-clamp-3 text-sm leading-6 text-[var(--muted-foreground)]">
          {description.split("\n\n")[0]}
        </p>
        <div className="flex items-start justify-between gap-2 border-t pt-4">
          <div className="self-center text-sm text-[var(--muted-foreground)]">
            <p>
              {credits} {credits === 1 ? "credit" : "credits"}
            </p>
            <p>
              {lessonCount} {lessonCount === 1 ? "lesson" : "lessons"} ·{" "}
              {formatDuration(durationSeconds)}
            </p>
            <p aria-live="polite">
              {likes} {likes === 1 ? "like" : "likes"}
            </p>
          </div>
          <div className="relative z-10 shrink-0">
            {signedIn ? (
              <LikeButton
                courseId={id}
                liked={likedByMe}
                onChange={onLikeChange}
              />
            ) : (
              <GuestLikeButton href={loginPath("/courses")} />
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
