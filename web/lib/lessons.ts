export type LessonSummary = {
  id: number;
  position: number;
  title: string;
  durationSeconds: number;
  isPreview: boolean;
};

export type AdminLessonSummary = LessonSummary & {
  hasVideo: boolean;
  videoType: "mp4" | "webm" | "mov" | null;
  videoSize: number | null;
};

export type AdminLesson = AdminLessonSummary & { description: string };

export function formatDuration(seconds: number) {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}
