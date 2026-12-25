/** On or off, saved at once. label says what it switches. */
export default function Switch({ on, label, className = "", ...props }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      className={`grid min-h-11 place-items-center disabled:opacity-60 ${className}`}
      {...props}
    >
      <span className={`flex h-6 w-10 rounded-full p-[3px] transition-colors ${on ? "justify-end bg-ink" : "bg-idle"}`}>
        <span className="size-[18px] rounded-full bg-white" />
      </span>
    </button>
  );
}
