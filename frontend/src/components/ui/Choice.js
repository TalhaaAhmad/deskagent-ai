const chosen = "border-ink bg-ink text-white";
const open = "border-field bg-white text-ink";

/** One of a few things to choose, such as a time or an area. on is whether it is the chosen one. */
export default function Choice({ on, className = "", ...props }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      className={`min-h-11 rounded-[10px] border px-3.5 disabled:cursor-default disabled:border-soft disabled:bg-soft disabled:text-faint ${on ? chosen : open} ${className}`}
      {...props}
    />
  );
}

/** The same inside a form: a checkbox, or with type="radio" one of several. It is sent with the form. */
export function Check({ type = "checkbox", children, ...props }) {
  return (
    <label
      className={`inline-flex min-h-11 cursor-pointer items-center rounded-[10px] border px-3.5 has-checked:border-ink has-checked:bg-ink has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ink ${open}`}
    >
      <input type={type} className="sr-only" {...props} />
      {children}
    </label>
  );
}

/** Choices that belong together, with their name above and a message below. */
export function Choices({ label, hint, error, children }) {
  const note = error ?? hint;
  return (
    <fieldset className="min-w-0">
      <legend className="pb-1.5 text-sm text-grey">{label}</legend>
      <div className="flex flex-wrap gap-2">{children}</div>
      {note && <p className={`pt-1.5 text-sm ${error ? "text-danger" : "text-grey"}`}>{note}</p>}
    </fieldset>
  );
}
