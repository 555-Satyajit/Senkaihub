import type { ComponentType } from "react";
import { ChevronRight } from "lucide-react";

export interface SettingsMenuItem<T extends string> {
  name: T;
  label: string;
  description: string;
  icon: ComponentType<{ className?: string }>;
}

interface SettingsMenuProps<T extends string> {
  groups: { title: string; items: SettingsMenuItem<T>[] }[];
  active: T;
  onPick: (name: T, row: HTMLButtonElement) => void;
}

/** The grouped list of sections, in the style of the clan Manage screen. */
export function SettingsMenu<T extends string>({ groups, active, onPick }: SettingsMenuProps<T>) {
  return groups.map((group) => (
    <div key={group.title} className="flex flex-col gap-1.5">
      <h2 className="px-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
        {group.title}
      </h2>
      <ul className="divide-y divide-border/40 overflow-hidden rounded-[14px] border border-border/60 bg-card">
        {group.items.map(({ name, label, description, icon: Icon }) => (
          <li key={name}>
            <button
              type="button"
              aria-current={name === active ? "true" : undefined}
              onClick={(event) => onPick(name, event.currentTarget)}
              className={`flex w-full cursor-pointer items-center gap-3 px-3.5 py-3 text-left transition-colors hover:bg-secondary/40 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none focus-visible:ring-inset ${
                name === active ? "lg:bg-secondary/70" : ""
              }`}
            >
              <span
                aria-hidden="true"
                className="flex size-9 shrink-0 items-center justify-center rounded-[10px] bg-secondary text-foreground/85"
              >
                <Icon className="size-4" />
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-foreground">{label}</span>
                <span className="block truncate text-xs text-muted-foreground">{description}</span>
              </span>
              <ChevronRight
                aria-hidden="true"
                className="size-4 shrink-0 text-muted-foreground/70 lg:hidden"
              />
            </button>
          </li>
        ))}
      </ul>
    </div>
  ));
}
