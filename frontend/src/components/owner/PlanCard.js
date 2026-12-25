import { useState } from "react";
import Button from "@/components/ui/Button";
import Drawing from "@/components/ui/Drawing";
import Icon from "@/components/ui/Icon";
import IconButton from "@/components/ui/IconButton";
import Panel from "@/components/ui/Panel";

const PEOPLE = ["add_technician", "edit_technician"];
const picture = ({ do: what, item, skill }) => {
  if (item === "message") return <Icon name="chat" size={22} className="text-grey" />;
  if (what === "set_hours") return <Icon name="calendar" size={22} className="text-grey" />;
  if (PEOPLE.includes(what)) return <Icon name="person" size={22} className="text-grey" />;
  if (!item && !skill) return <Icon name="write" size={22} className="text-grey" />;
  return <Drawing skill={skill} name={item ?? ""} size={34} />;
};

/**
 * What the AI wants to do, step by step, with the facts to check. Nothing happens before the owner's yes.
 * result is "done", "no", "old" (a newer plan replaced it) or null while it waits.
 * onYes gets the plan without the steps the owner left out. notice says why it has to be checked again.
 */
export default function PlanCard({ plan, result, busy, problem, notice, onYes, onNo }) {
  const [left, setLeft] = useState([]); // indexes of the steps that are left out
  const waits = !result;
  const steps = plan.shown.map((step, index) => ({ step, index })).filter(({ index }) => !left.includes(index));
  const keep = (list) => list.filter((_, index) => !left.includes(index));
  const serious = steps.some(({ step }) => step.serious);
  const heading = { done: "Done", no: "Not done", old: "Replaced by the plan below" }[result] ?? "Is this correct?";

  return (
    <Panel aria-label={heading} className={`animate-in overflow-hidden ${result === "no" || result === "old" ? "opacity-60" : ""}`}>
      <h3 className="flex items-center gap-2 px-4 pt-4 pb-1 font-medium">
        {result === "done" && <Icon name="check" size={19} className="text-good" />}
        {heading}
      </h3>
      <ol className="px-4">
        {steps.map(({ step, index }, n) => (
          <li key={index} className="flex gap-3 border-b border-line py-3.5 last:border-b-0">
            <span className="grid h-6 w-[34px] flex-none place-items-center">{picture(step)}</span>
            <div className="min-w-0 flex-1 leading-[1.4]">
              <div className="flex items-start gap-1">
                <strong className="min-w-0 flex-1 pt-0.5 break-words">
                  {steps.length > 1 && <span className="font-normal text-grey">{n + 1}. </span>}
                  {step.title}
                </strong>
                {waits && steps.length > 1 && (
                  <IconButton
                    icon="close"
                    size={15}
                    label={`Leave out: ${step.title}`}
                    disabled={busy}
                    onClick={() => setLeft([...left, index])}
                    className="-my-2 -mr-3 text-grey"
                  />
                )}
              </div>
              {step.text && (
                <p className="my-2 w-fit rounded-[16px] rounded-br-[5px] bg-ink px-3.5 py-2 break-words whitespace-pre-line text-white">{step.text}</p>
              )}
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 pt-1">
                {step.facts.map(({ name, value, before }) => (
                  <div key={name} className="contents">
                    <dt className="text-grey">{name}</dt>
                    <dd className="min-w-0 break-words tabular-nums">
                      {before && (
                        <>
                          <s className="text-faint">
                            <span className="sr-only">Before: </span>
                            {before}
                          </s>{" "}
                          <Icon name="arrow" size={13} className="inline text-grey" />{" "}
                        </>
                      )}
                      <span className={before ? "font-medium" : ""}>{value}</span>
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          </li>
        ))}
      </ol>
      {waits && (
        <div className="border-t border-line bg-soft p-4">
          {notice && <p className="pb-3 text-warn">{notice}</p>}
          {serious && <p className="pb-3 text-danger">A cancelled request can’t be opened again.</p>}
          {problem && (
            <p role="alert" className="pb-3 text-danger">
              {problem}
            </p>
          )}
          <div className="flex gap-2">
            <Button look="fill" className="flex-1" disabled={busy} onClick={() => onYes({ steps: keep(plan.steps), shown: keep(plan.shown) })}>
              {busy ? "One moment" : "Yes, do it"}
            </Button>
            <Button className="flex-1" disabled={busy} onClick={onNo}>
              No
            </Button>
          </div>
          <p className="pt-2.5 text-sm text-grey">Something to change? Just write it below.</p>
        </div>
      )}
    </Panel>
  );
}
