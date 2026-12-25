/** The white card with a soft shadow that holds something to decide. */
export default function Panel({ as: Tag = "section", className = "p-[18px] sm:p-[22px]", ...props }) {
  return <Tag className={`rounded-2xl bg-white shadow-card ${className}`} {...props} />;
}
