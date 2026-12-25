/** On or off, saved at once. label says what it switches. */
export default function Switch({ on, label, ...props }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      className="-m-2 grid size-fit place-items-center rounded-full p-2 disabled:opacity-60"
      {...props}
    >
      <span className={`flex h-7 w-12 rounded-full p-[3px] ${on ? "justify-end bg-good-ink" : "bg-off-ink"}`}>
        <span className="size-[22px] rounded-full bg-white" />
      </span>
    </button>
  );
}
