"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { 
  Home, 
  Trophy, 
  Tv 
} from "lucide-react";
import { ClanBannerGuildIcon } from "@/components/icons/clan-banner-guild-icon";
import { isNavItemActive } from "./nav-active";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { useCurrentUser } from "@/features/auth";

interface NavItem {
  icon?: React.ElementType;
  label: string;
  href: string;
  isAvatar?: boolean;
}

const mobileNavItems: NavItem[] = [
  { icon: Home, label: "Feeds", href: "/feed" },
  { icon: ClanBannerGuildIcon, label: "Clans", href: "/clans" },
  { icon: Trophy, label: "The Apex", href: "/apex" },
  { icon: Tv, label: "Chronicles", href: "/chronicles" },
  { label: "Profile", href: "/profile", isAvatar: true },
];

export function MobileBottomNav() {
  const pathname = usePathname();
  const { user } = useCurrentUser();
  // A clan's page and its spoiler vaults share the clan's own bottom bar.
  if (/^\/clan\/[^/]+(\/vaults\/\d+)?\/?$/.test(pathname ?? "")) return null;
  const avatarInitial = (user?.username || "U").slice(0, 1).toUpperCase();

  return (
    <nav 
      aria-label="Mobile Navigation" 
      className="md:hidden fixed bottom-0 left-0 right-0 z-50 bg-card border-t border-border/60 pb-[env(safe-area-inset-bottom)] shadow-[0_-8px_30px_rgba(0,0,0,0.6)]"
    >
      <div className="flex items-center justify-around h-[68px] max-w-lg mx-auto relative px-4">
        {mobileNavItems.map((item, index) => {
          const Icon = item.icon;
          const isActive = isNavItemActive(item.href, pathname);
          const isFirst = index === 0;
          const isLast = index === mobileNavItems.length - 1;

          if (isActive) {
            return (
              <div 
                key={item.label} 
                className="relative flex-1 flex flex-col items-center justify-center -top-3.5 group select-none"
              >
                {/* Left Outer Inverted Smooth Curve (Subtractive Hole Flange) - hide if first item to avoid viewport edge clip */}
                {!isFirst && (
                  <div 
                    className="absolute -left-3.5 top-3.5 w-3.5 h-3.5 overflow-hidden pointer-events-none" 
                    aria-hidden="true"
                  >
                    <div className="w-full h-full rounded-tr-xl bg-card shadow-[-4px_-4px_0_4px_var(--background)]" />
                  </div>
                )}

                {/* Sunken Hole Cutout Well blending directly with page background */}
                <div 
                  className="w-14 h-14 rounded-full bg-background border-4 border-card flex items-center justify-center shadow-[0_4px_16px_rgba(0,0,0,0.6)]"
                >
                  <Link
                    href={item.href}
                    aria-label={item.label}
                    aria-current="page"
                    className="w-11 h-11 rounded-full flex items-center justify-center text-primary-foreground shadow-lg shadow-primary/40 transition-transform active:scale-95"
                    style={{ background: "var(--gradient-btn)" }}
                  >
                    {item.isAvatar ? (
                      <Avatar className="w-9 h-9 rounded-full ring-2 ring-primary-foreground/40">
                        {user?.avatar_url && (
                          <AvatarImage src={user.avatar_url} alt={user.username} />
                        )}
                        <AvatarFallback className="text-[10px] bg-secondary text-foreground">{avatarInitial}</AvatarFallback>
                      </Avatar>
                    ) : (
                      Icon && (
                        <Icon 
                          aria-hidden="true" 
                          focusable="false" 
                          className="w-5 h-5 stroke-[2.6]" 
                        />
                      )
                    )}
                  </Link>
                </div>

                {/* Right Outer Inverted Smooth Curve (Subtractive Hole Flange) - hide if last item to avoid viewport edge clip */}
                {!isLast && (
                  <div 
                    className="absolute -right-3.5 top-3.5 w-3.5 h-3.5 overflow-hidden pointer-events-none" 
                    aria-hidden="true"
                  >
                    <div className="w-full h-full rounded-tl-xl bg-card shadow-[4px_-4px_0_4px_var(--background)]" />
                  </div>
                )}

                {/* Active Text Label */}
                <span className="text-[10px] font-bold text-foreground mt-0.5 tracking-tight">
                  {item.label}
                </span>
              </div>
            );
          }

          return (
            <Link
              key={item.label}
              href={item.href}
              aria-label={item.label}
              className="flex-1 flex flex-col items-center justify-center py-2 text-muted-foreground hover:text-foreground active:scale-95 transition-all select-none"
            >
              <div className="w-10 h-7 flex items-center justify-center">
                {item.isAvatar ? (
                  <Avatar className="w-6 h-6 rounded-full after:border-0">
                    {user?.avatar_url && (
                      <AvatarImage src={user.avatar_url} alt={user.username} />
                    )}
                    <AvatarFallback className="text-[9px] bg-secondary text-foreground">{avatarInitial}</AvatarFallback>
                  </Avatar>
                ) : (
                  Icon && (
                    <Icon 
                      aria-hidden="true" 
                      focusable="false" 
                      className="w-5 h-5 stroke-[1.9] transition-transform" 
                    />
                  )
                )}
              </div>
              <span className="text-[10px] mt-0.5 tracking-tight font-medium text-muted-foreground">
                {item.label}
              </span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
