import Image from "next/image";
import Link from "next/link";

interface AuthPageShellProps {
  headerAction?: React.ReactNode;
  children: React.ReactNode;
}

export function AuthBrand({ size = "md" }: { size?: "md" | "lg" }) {
  return (
    <span className="flex items-center gap-2.5">
      <span className="relative size-8 rounded-full overflow-hidden bg-primary/20 flex items-center justify-center shrink-0">
        <Image src="/mainlogo.png" alt="" width={32} height={32} className="object-contain" priority />
      </span>
      <span
        className={`font-heading font-black tracking-wider uppercase text-foreground ${
          size === "lg" ? "text-xl" : "text-lg"
        }`}
      >
        Senkai<span className="text-primary">Hub</span>
      </span>
    </span>
  );
}

/** Header, centered content, and footer shared by the sign-in and onboarding pages. */
export function AuthPageShell({ headerAction, children }: AuthPageShellProps) {
  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col justify-between">
      <header className="w-full px-6 py-5 max-w-7xl mx-auto flex items-center justify-between">
        <Link href="/feed" aria-label="SenkaiHub home">
          <AuthBrand />
        </Link>
        {headerAction}
      </header>

      <main className="flex-1 flex items-center justify-center px-4 py-8">{children}</main>

      <footer className="w-full px-6 py-5 border-t border-border/40 max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-muted-foreground">
        <p>&copy; {new Date().getFullYear()} SenkaiHub. All rights reserved.</p>
        <nav aria-label="Legal" className="flex items-center gap-5">
          <Link href="/terms" className="hover:text-foreground transition-colors">
            Terms of Service
          </Link>
          <Link href="/privacy" className="hover:text-foreground transition-colors">
            Privacy Policy
          </Link>
        </nav>
      </footer>
    </div>
  );
}
