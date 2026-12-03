import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { levelLabels, type Course } from "@/lib/courses";

export function CourseCard({ id, title, description, credits, likes, isElective, level }: Course) {
  return (
    <Card className="flex h-full flex-col transition-colors hover:border-blue-400">
      <CardHeader>
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <Badge variant="secondary">{levelLabels[level]}</Badge>
          {isElective && <Badge variant="outline">Факультатив</Badge>}
        </div>
        <CardTitle className="leading-snug">
          <Link href={`/courses/${id}`} className="rounded hover:underline">{title}</Link>
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-1 flex-col gap-5">
        <p className="flex-1 text-sm leading-6 text-[var(--muted-foreground)]">{description}</p>
        <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-4 text-sm text-[var(--muted-foreground)]">
          <span>Кредиты {credits}</span>
          <span>Лайки {likes}</span>
        </div>
      </CardContent>
    </Card>
  );
}
