/** Stands in for a page until it is built. Delete this file when nothing uses it. */
export default function NotBuilt({ title, folder }) {
  return (
    <div className="px-4 py-7 sm:px-9">
      <h1 className="text-[32px] leading-tight font-extrabold tracking-tight">{title}</h1>
      <p className="pt-1.5 text-[17px] text-grey">Not built yet. Read AGENTS.md in {folder}.</p>
    </div>
  );
}
