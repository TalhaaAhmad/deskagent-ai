import Icon from "@/components/ui/Icon";

/** A round button with only an icon. label is read aloud. */
export default function IconButton({ icon, label, size = 19, className = "text-grey", ...props }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={`grid size-11 flex-none place-items-center rounded-full disabled:cursor-default disabled:opacity-40 ${className}`}
      {...props}
    >
      <Icon name={icon} size={size} />
    </button>
  );
}
