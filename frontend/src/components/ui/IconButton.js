import Icon from "@/components/ui/Icon";

/** A square button with only an icon. label is read aloud. look is soft or plain. */
export default function IconButton({ icon, label, look = "soft", className = "", ...props }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={`grid size-11 flex-none place-items-center rounded-xl disabled:opacity-60 ${
        look === "soft" ? "bg-soft text-brand" : "bg-page text-ink"
      } ${className}`}
      {...props}
    >
      <Icon name={icon} size={20} />
    </button>
  );
}
