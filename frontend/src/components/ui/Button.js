const LOOKS = {
  fill: "bg-brand px-[18px] text-white",
  line: "border border-field bg-white px-4 text-ink",
  text: "px-3 text-grey",
};

const looks = (look, className) =>
  `inline-flex min-h-11 items-center justify-center gap-2 rounded-[10px] font-medium whitespace-nowrap disabled:cursor-default disabled:opacity-45 ${LOOKS[look] ?? LOOKS.line} ${className}`;

/** look is fill for the one main button, line for another choice, or text for a quiet one. */
export default function Button({ look = "line", className = "", type = "button", ...props }) {
  return <button type={type} className={looks(look, className)} {...props} />;
}

/** The same for something that isn't a button, such as a phone link: as={Link} or as="a". */
export function ButtonLink({ as: Tag = "a", look = "line", className = "", ...props }) {
  return <Tag className={looks(look, className)} {...props} />;
}
