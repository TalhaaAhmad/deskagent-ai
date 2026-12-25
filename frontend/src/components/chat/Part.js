import Panel from "@/components/ui/Panel";

/** A live part of the chat: the card in which the customer chooses, fills in or confirms. label is read aloud. */
export default function Part({ label, className = "p-[18px] sm:p-[22px]", children }) {
  return (
    <Panel aria-label={label} className={`animate-in ${className}`}>
      {children}
    </Panel>
  );
}

/** Words on the left and the main button on the right. On a phone the button fills the width. */
export function PartEnd({ note, tone = "text-grey", children }) {
  return (
    <div className="flex flex-col gap-3 pt-[18px] sm:flex-row sm:items-center sm:justify-between">
      <span role="status" className={`text-[15px] ${tone}`}>
        {note}
      </span>
      {children}
    </div>
  );
}
