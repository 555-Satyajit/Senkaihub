import { useId } from "react";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

interface SeasonPickerProps {
  seasons: number[];
  value: number;
  onChange: (season: number) => void;
}

export function SeasonPicker({ seasons, value, onChange }: SeasonPickerProps) {
  const id = useId();
  return (
    <div className="flex items-center gap-2">
      <Label htmlFor={id} className="sr-only">
        Season
      </Label>
      <Select value={value} onValueChange={(season) => season !== null && onChange(season)}>
        <SelectTrigger id={id} className="w-36">
          <SelectValue>{(season: number) => `Season ${season}`}</SelectValue>
        </SelectTrigger>
        <SelectContent alignItemWithTrigger={false} className="max-h-72">
          {seasons.map((season) => (
            <SelectItem key={season} value={season}>
              Season {season}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}
