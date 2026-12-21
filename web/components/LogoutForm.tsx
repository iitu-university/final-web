"use client";

import { useFormStatus } from "react-dom";
import { logout } from "@/app/account/actions";
import { Button } from "@/components/ui/button";

function LogoutButton() {
  const { pending } = useFormStatus();
  return (
    <Button
      type="submit"
      variant="outline"
      disabled={pending}
      aria-busy={pending}
    >
      {pending ? "Logging out…" : "Log out"}
    </Button>
  );
}

export function LogoutForm() {
  return (
    <form action={logout} className="mt-8">
      <LogoutButton />
    </form>
  );
}
