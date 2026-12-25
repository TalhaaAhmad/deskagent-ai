import Icon from "@/components/ui/Icon";

// The skills of services, and part for a product: an icon and its colours.
export const KINDS = {
  ac: ["ac", "bg-ac text-ac-ink"],
  plumbing: ["drop", "bg-plumbing text-plumbing-ink"],
  electrical: ["bolt", "bg-electrical text-electrical-ink"],
  geyser: ["flame", "bg-geyser text-geyser-ink"],
  part: ["box", "bg-part text-part-ink"],
};

/** The coloured square that shows a kind of work. kind is a skill, or part. name picks a better icon for a remote. */
export default function KindBadge({ kind, name = "", className = "size-11" }) {
  const [icon, colours] = KINDS[kind ?? "part"] ?? ["home", "bg-soft text-brand"];
  return (
    <span className={`grid flex-none place-items-center rounded-[14px] ${colours} ${className}`}>
      <Icon name={/remote/i.test(name) && !kind ? "remote" : icon} />
    </span>
  );
}
