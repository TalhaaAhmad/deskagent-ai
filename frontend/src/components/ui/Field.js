import { useId } from "react";

const HEIGHTS = { textarea: "min-h-28 py-2.5" };
const GROWS = "block min-h-[46px] resize-none py-[11px] leading-[1.45] field-sizing-content";

/**
 * A labelled input. error comes from ApiError.fields. For other inputs pass as="select" or as="textarea".
 * grows: a textarea that starts as one line and shows everything in it.
 */
export default function Field({ label, hint, error, as: Input = "input", grows = false, className = "", ...props }) {
  const id = useId();
  const note = error ?? hint;
  return (
    <div className={`min-w-0 ${className}`}>
      <label htmlFor={id} className="block pb-1.5 text-sm text-grey">
        {label}
      </label>
      <Input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={note ? `${id}-note` : undefined}
        // 16 pixels on a phone, because a smaller size makes it zoom in.
        className={`${grows ? GROWS : (HEIGHTS[Input] ?? "h-[46px]")} w-full rounded-[10px] border bg-white px-[13px] text-base disabled:bg-soft disabled:text-faint md:text-[length:inherit] ${
          error ? "border-danger" : "border-field"
        }`}
        {...props}
      />
      {note && (
        <p id={`${id}-note`} className={`pt-1.5 text-sm ${error ? "text-danger" : "text-grey"}`}>
          {note}
        </p>
      )}
    </div>
  );
}
