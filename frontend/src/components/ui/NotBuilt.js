/** Stands in for a page until it is built. Delete this file when nothing uses it. */
export default function NotBuilt({ title, folder }) {
  return (
    <div className="mx-auto max-w-[1360px] px-4 py-7 sm:px-10">
      <h1 className="text-[34px] leading-tight font-bold">{title}</h1>
      <p className="pt-1.5 text-lg text-grey">Not built yet. Read AGENTS.md in {folder}.</p>
    </div>
  );
}
