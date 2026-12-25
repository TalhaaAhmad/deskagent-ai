import IconButton from "@/components/ui/IconButton";

/** How many, with - and +. name is what is counted. */
export default function Stepper({ name, value, least = 0, most, busy, onChange }) {
  return (
    <span className="-mx-1 flex items-center">
      <IconButton icon="minus" size={18} label={`${name} kam karein`} disabled={busy || value <= least} onClick={() => onChange(value - 1)} />
      <span className="min-w-[22px] text-center font-medium tabular-nums">{value}</span>
      <IconButton
        icon="plus"
        size={18}
        label={`${name} barhayein`}
        className="text-ink"
        disabled={busy || value >= most}
        onClick={() => onChange(value + 1)}
      />
    </span>
  );
}
