import type { ComponentType } from "react";
import Link from "next/link";
import { ChevronRight } from "lucide-react";

interface RowText {
  label: string;
  description: string;
  icon: ComponentType<{ className?: string }>;
}

export type SettingsMenuItem<T extends string> = RowText &
  (
    | { /** Opens a section beside or below the menu. */ section: T }
    | { /** Leads to a page, or opens an email. */ href: string }
    | { /** Does something right here. */ onSelect: () => void; isBusy: boolean }
  );

interface SettingsMenuProps<T extends string> {
  groups: { title: string; items: SettingsMenuItem<T>[] }[];
  active: T;
  onPick: (section: T, row: HTMLButtonElement) => void;
}

const ROW_CLASSES =
  "flex w-full cursor-pointer items-center gap-3 px-3.5 py-3 text-left transition-colors hover:bg-secondary/40 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none focus-visible:ring-inset disabled:opacity-50";

/** The grouped list of sections, links and actions, in the style of the clan Manage screen. */
export function SettingsMenu<T extends string>({ groups, active, onPick }: SettingsMenuProps<T>) {
  return groups.map((group) => (
    <div key={group.title} className="flex flex-col gap-1.5">
      <h2 className="px-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
        {group.title}
      </h2>
      <ul className="divide-y divide-border/40 overflow-hidden rounded-[14px] border border-border/60 bg-card">
        {group.items.map((item) => (
          <li key={item.label}>
            <MenuRow item={item} active={active} onPick={onPick} />
          </li>
        ))}
      </ul>
    </div>
  ));
}

interface MenuRowProps<T extends string> extends Pick<SettingsMenuProps<T>, "active" | "onPick"> {
  item: SettingsMenuItem<T>;
}

function MenuRow<T extends string>({ item, active, onPick }: MenuRowProps<T>) {
  if ("href" in item) {
    const content = <RowContent {...item} hasChevron />;
    return item.href.startsWith("/") ? (
      <Link href={item.href} className={ROW_CLASSES}>
        {content}
      </Link>
    ) : (
      <a href={item.href} className={ROW_CLASSES}>
        {content}
      </a>
    );
  }
  if ("onSelect" in item) {
    return (
      <button type="button" disabled={item.isBusy} onClick={item.onSelect} className={ROW_CLASSES}>
        <RowContent {...item} />
      </button>
    );
  }
  const isActive = item.section === active;
  return (
    <button
      type="button"
      aria-current={isActive ? "true" : undefined}
      onClick={(event) => onPick(item.section, event.currentTarget)}
      className={`${ROW_CLASSES} ${isActive ? "lg:bg-secondary/70" : ""}`}
    >
      <RowContent {...item} hasChevron />
    </button>
  );
}

function RowContent({
  label,
  description,
  icon: Icon,
  hasChevron = false,
}: RowText & { hasChevron?: boolean }) {
  return (
    <>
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
      {hasChevron && (
        <ChevronRight
          aria-hidden="true"
          className="size-4 shrink-0 text-muted-foreground/70 lg:hidden"
        />
      )}
    </>
  );
}
