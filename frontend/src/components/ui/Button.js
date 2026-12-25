const LOOKS = {
  fill: "bg-brand text-white",
  soft: "bg-soft text-brand",
  line: "border-[1.5px] border-field bg-white text-ink",
};

/** look is fill, soft or line. */
export default function Button({ look = "line", className = "", type = "button", ...props }) {
  return (
    <button
      type={type}
      className={`inline-flex min-h-12 items-center justify-center gap-2 rounded-xl px-[18px] font-semibold whitespace-nowrap disabled:opacity-60 ${LOOKS[look]} ${className}`}
      {...props}
    />
  );
}
