import type { LucideIcon } from "lucide-react";

interface ProfileEmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
}

export function ProfileEmptyState({ icon: Icon, title, description }: ProfileEmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-14 px-6 text-center rounded-lg border border-dashed border-border/60 bg-card/40">
      <Icon aria-hidden="true" className="size-8 text-muted-foreground" />
      <p className="font-heading font-semibold text-sm text-foreground">{title}</p>
      <p className="text-xs text-muted-foreground max-w-xs">{description}</p>
    </div>
  );
}
