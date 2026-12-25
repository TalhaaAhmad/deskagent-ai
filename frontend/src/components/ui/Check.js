/** A checkbox, or with type="radio" one of several choices, in a box that is easy to tap. */
export default function Check({ type = "checkbox", children, ...props }) {
  return (
    <label className="flex min-h-[46px] cursor-pointer items-center gap-[9px] rounded-[14px] border-[1.5px] border-field bg-white px-4 font-medium has-disabled:opacity-60">
      <input type={type} className="size-5 flex-none accent-brand" {...props} />
      {children}
    </label>
  );
}

/** Checks that belong together, with their name above and a message below. */
export function CheckGroup({ label, hint, error, children }) {
  const note = error ?? hint;
  return (
    <fieldset className="min-w-0">
      <legend className="pb-2 text-[15px] font-semibold">{label}</legend>
      <div className="flex flex-wrap gap-2.5">{children}</div>
      {note && <p className={`pt-1.5 ${error ? "text-danger" : "text-grey"}`}>{note}</p>}
    </fieldset>
  );
}
