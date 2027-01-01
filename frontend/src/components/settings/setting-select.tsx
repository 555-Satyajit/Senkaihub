import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { SettingRow } from "./settings-card";

interface SettingSelectProps<T extends string> {
  id: string;
  label: string;
  description: string;
  value: string;
  /** What the closed select says. */
  valueLabel: string;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}

/** A row with a choice. `value` may be none of the options, for a state nobody can pick. */
export function SettingSelect<T extends string>({
  id,
  label,
  description,
  value,
  valueLabel,
  options,
  onChange,
}: SettingSelectProps<T>) {
  return (
    <SettingRow id={id} label={label} description={description}>
      <Select
        value={value}
        onValueChange={(picked) => {
          const option = options.find((known) => known.value === picked);
          if (option) onChange(option.value);
        }}
      >
        <SelectTrigger
          id={id}
          aria-labelledby={`${id}-label`}
          aria-describedby={`${id}-help`}
          className="w-36 shrink-0 cursor-pointer rounded-full pl-3"
        >
          <SelectValue>{valueLabel}</SelectValue>
        </SelectTrigger>
        <SelectContent align="end" alignItemWithTrigger={false} className="w-auto min-w-48">
          {options.map((option) => (
            <SelectItem key={option.value} value={option.value}>
              {option.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </SettingRow>
  );
}
