import Link from "next/link";
import { LogIn, LogOut } from "lucide-react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

interface AccountActionButtonProps {
  isSignedIn: boolean;
  isLoggingOut: boolean;
  onLogout: () => void;
}

/** Sidebar footer action: log out when signed in, sign in otherwise. */
export function AccountActionButton({ isSignedIn, isLoggingOut, onLogout }: AccountActionButtonProps) {
  if (!isSignedIn) {
    return (
      <Tooltip>
        <TooltipTrigger
          render={
            <Link
              href="/login"
              aria-label="Sign in"
              className="w-11 h-11 rounded-2xl text-muted-foreground hover:bg-primary/15 hover:text-primary flex items-center justify-center transition-colors"
            />
          }
        >
          <LogIn aria-hidden="true" focusable="false" className="w-5 h-5 stroke-[1.8]" />
        </TooltipTrigger>
        <TooltipContent side="right">
          <p className="font-medium text-xs">Sign in</p>
        </TooltipContent>
      </Tooltip>
    );
  }

  return (
    <Tooltip>
      <TooltipTrigger
        aria-label="Log out"
        onClick={onLogout}
        disabled={isLoggingOut}
        className="w-11 h-11 rounded-2xl text-muted-foreground hover:bg-destructive/15 hover:text-destructive flex items-center justify-center transition-colors cursor-pointer disabled:opacity-50"
      >
        <LogOut aria-hidden="true" focusable="false" className="w-5 h-5 stroke-[1.8]" />
      </TooltipTrigger>
      <TooltipContent side="right">
        <p className="font-medium text-xs text-destructive">Log out</p>
      </TooltipContent>
    </Tooltip>
  );
}
