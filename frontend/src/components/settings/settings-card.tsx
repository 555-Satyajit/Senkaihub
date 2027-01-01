import type { ReactNode } from "react";

interface SettingsCardProps {
  title: string;
  /** One or more rows; lines are drawn between them. */
  children: ReactNode;
}

/** A titled group of rows, in the style of the clan Manage screen. */
export function SettingsCard({ title, children }: SettingsCardProps) {
  return (
    <section className="flex flex-col gap-1.5">
      <h3 className="px-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
        {title}
      </h3>
      <div className="divide-y divide-border/40 overflow-hidden rounded-[14px] border border-border/60 bg-card">
        {children}
      </div>
    </section>
  );
}

/** A row that only shows something. */
export function SettingValue({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 px-3.5 py-3">
      <dt className="shrink-0 text-sm font-semibold">{label}</dt>
      <dd className="min-w-0 text-right text-sm wrap-anywhere text-muted-foreground">{value}</dd>
    </div>
  );
}

interface SettingRowProps {
  /** The control's id: the name is its label, and the description has the id `{id}-help`. */
  id: string;
  label: string;
  description: string;
  /** The control. */
  children: ReactNode;
}

export function SettingRow({ id, label, description, children }: SettingRowProps) {
  return (
    <div className="flex items-center justify-between gap-4 px-3.5 py-3">
      <div className="min-w-0">
        <label htmlFor={id} id={`${id}-label`} className="cursor-pointer text-sm font-semibold">
          {label}
        </label>
        <p id={`${id}-help`} className="text-xs leading-relaxed text-muted-foreground">
          {description}
        </p>
      </div>
      {children}
    </div>
  );
}
