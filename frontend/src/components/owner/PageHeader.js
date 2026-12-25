/** The top of a dashboard page. children go on the right, such as a search field or the main button. */
export default function PageHeader({ title, note, children }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-[28px] leading-[1.15] font-medium tracking-[-0.035em] md:text-[32px]">{title}</h1>
        {note && <p className="pt-2 text-grey md:text-base">{note}</p>}
      </div>
      {children}
    </div>
  );
}
