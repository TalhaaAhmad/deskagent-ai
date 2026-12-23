const LOOKS = {
  fill: "border-brand bg-brand text-white",
  line: "border-brand bg-white text-brand",
  danger: "border-danger bg-danger text-white",
  dangerLine: "border-danger bg-white text-danger",
};

/** look is fill, line, danger or dangerLine. */
export default function Button({ look = "line", className = "", type = "button", ...props }) {
  return (
    <button
      type={type}
      className={`min-h-11 rounded-lg border-[1.5px] px-4 font-semibold whitespace-nowrap disabled:opacity-60 ${LOOKS[look]} ${className}`}
      {...props}
    />
  );
}
