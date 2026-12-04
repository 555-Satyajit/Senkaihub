import { Button } from "@/components/ui/button";

interface BackToSignInButtonProps {
  onClick: () => void;
  isPending: boolean;
}

export function BackToSignInButton({ onClick, isPending }: BackToSignInButtonProps) {
  return (
    <Button
      type="button"
      variant="outline"
      size="sm"
      onClick={onClick}
      disabled={isPending}
      className="text-xs font-medium text-muted-foreground hover:text-foreground px-3 rounded-lg border-border/80 hover:bg-secondary/60"
    >
      Back to Sign In
    </Button>
  );
}
