import type { ReactNode } from "react";

/** A calm, centred message for empty and error moments. */
export function StatePanel({
  icon,
  title,
  children,
  role = "status",
}: {
  icon?: ReactNode;
  title: string;
  children?: ReactNode;
  role?: "status" | "alert";
}) {
  return (
    <div role={role} className="mx-auto flex max-w-md flex-col items-center px-6 py-20 text-center">
      {icon && <div className="mb-6 text-terracotta">{icon}</div>}
      <h2 className="text-[2.2rem]">{title}</h2>
      {children && <div className="mt-3 space-y-5 text-stone-deep">{children}</div>}
    </div>
  );
}