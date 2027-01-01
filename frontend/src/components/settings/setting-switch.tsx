import { Switch } from "@/components/ui/switch";
import { SettingRow } from "./settings-card";

interface SettingSwitchProps {
  id: string;
  label: string;
  description: string;
  isOn: boolean;
  onChange: (isOn: boolean) => void;
}

export function SettingSwitch({ id, label, description, isOn, onChange }: SettingSwitchProps) {
  return (
    <SettingRow id={id} label={label} description={description}>
      <Switch
        id={id}
        checked={isOn}
        onCheckedChange={onChange}
        aria-describedby={`${id}-help`}
        className="cursor-pointer"
      />
    </SettingRow>
  );
}
