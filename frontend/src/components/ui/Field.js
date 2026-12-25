import { useId } from "react";

/** A labelled input. error comes from ApiError.fields. For other inputs pass as="select" or as="textarea". */
export default function Field({ label, hint, error, as: Input = "input", className = "", ...props }) {
  const id = useId();
  const note = error ?? hint;
  return (
    <div className={className}>
      <label htmlFor={id} className="block pb-[5px] text-[15px] font-semibold">
        {label}
      </label>
      <Input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={note ? `${id}-note` : undefined}
        className={`${Input === "textarea" ? "min-h-[118px] py-2.5" : "h-12"} w-full rounded-xl border-[1.5px] bg-white px-3 disabled:bg-off ${error ? "border-danger" : "border-field"}`}
        {...props}
      />
      {note && (
        <p id={`${id}-note`} className={`pt-1.5 ${error ? "text-danger" : "text-grey"}`}>
          {note}
        </p>
      )}
    </div>
  );
}
