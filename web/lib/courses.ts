export type Level = "beginner" | "intermediate" | "advanced";

export const levelLabels: Record<Level, string> = {
  beginner: "Beginner",
  intermediate: "Intermediate",
  advanced: "Advanced",
};

export type Course = {
  id: string;
  title: string;
  description: string;
  credits: number;
  isElective: boolean;
  likes: number;
  level: Level;
  enrolledCount: number;
  lessonCount: number;
  durationSeconds: number;
};

export type CourseDetail = Course & {
  likedByMe: boolean;
  isFavorite: boolean | null;
};
export type CourseLike = Pick<CourseDetail, "likedByMe" | "likes">;
export type CatalogPage = { courses: CourseDetail[]; total: number };
export const catalogPageSize = 6;

export async function readCatalog(response: Response): Promise<CatalogPage> {
  if (!response.ok) throw new Error("Could not load courses");
  const courses: CourseDetail[] = await response.json();
  return {
    courses,
    total: Number(response.headers.get("X-Total-Count") ?? courses.length),
  };
}
