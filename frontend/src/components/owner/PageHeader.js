/** The top of every dashboard page. children go on the right, such as a search field. */
export default function PageHeader({ title, note, children }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3.5 pb-[22px]">
      <div>
        <h1 className="text-[32px] leading-[1.15] font-extrabold tracking-tight">{title}</h1>
        {note && <p className="pt-1.5 text-[17px] text-grey">{note}</p>}
      </div>
      {children}
    </div>
  );
}
