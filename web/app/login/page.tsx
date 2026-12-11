import { redirect } from "next/navigation";
import { AuthForm } from "@/components/AuthForm";
import { getSession } from "@/lib/dal";
import { safeNext } from "@/lib/redirect";

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string; reason?: string }>;
}) {
  const { next, reason } = await searchParams;
  if (await getSession()) redirect("/my-courses");
  return (
    <AuthForm
      mode="login"
      next={safeNext(next)}
      expired={reason === "session"}
    />
  );
}
