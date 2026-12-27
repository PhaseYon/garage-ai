import { CONDITION_LABELS } from "@/lib/items";

export function ConditionOptions() {
  return Object.entries(CONDITION_LABELS).map(([condition, label]) => (
    <option key={condition} value={condition}>
      {label}
    </option>
  ));
}
