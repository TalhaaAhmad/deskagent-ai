"use client";

import { useState } from "react";
import Part, { PartEnd } from "@/components/chat/Part";
import Button from "@/components/ui/Button";
import Choice from "@/components/ui/Choice";
import Drawing from "@/components/ui/Drawing";
import { customer } from "@/lib/api";
import { day, moveDate, noon, rupees, time } from "@/lib/format";

/**
 * Days and free times from the server. booking is the visit in the draft. change is the booking that moves instead,
 * and then the button confirms the new time. onKeep gets the time.
 */
export default function Times({ days: first, booking, area, change, busy, onKeep }) {
  const [days, setDays] = useState(first);
  const [picked, setPicked] = useState({}); // { date, startAt }
  const [looking, setLooking] = useState(false);
  const [note, setNote] = useState(null);

  const saved = booking?.start_at;
  const open = days.filter((option) => option.slots.length);
  const date = picked.date ?? (open.find((option) => option.slots.some((s) => s.start_at === saved)) ?? open[0])?.date;
  const slots = days.find((option) => option.date === date)?.slots ?? [];
  const startAt = slots.find((slot) => slot.start_at === (picked.startAt ?? saved))?.start_at;
  const minutes = slots.length ? (new Date(slots[0].end_at) - new Date(slots[0].start_at)) / 60000 : 0;
  const closed = days.filter((option) => !option.slots.length).map((option) => day(noon(option.date)).split(" ")[0]);

  /** The days after these. The AI isn't needed for that. */
  async function later() {
    setLooking(true);
    setNote(null);
    try {
      const found = await customer.slots(booking.service_id, area, moveDate(days.at(-1).date, 1));
      if (found.days.length) {
        setDays(found.days);
        setPicked({});
      } else setNote("Is ke baad abhi koi waqt nahi khula.");
    } catch (problem) {
      setNote(problem.message);
    }
    setLooking(false);
  }

  const when = startAt && `${day(startAt).split(" ").slice(0, 2).join(" ")}, ${time(startAt)}`;
  const hint = closed.length ? `${closed.join(", ")} ko jagah nahi` : booking && `Visit fee ${rupees(booking.visit_fee)} alag hai`;
  return (
    <Part label="Waqt chunein">
      <div className="flex items-center gap-3.5">
        <Drawing skill={change?.skill ?? booking?.skill} name={change?.summary ?? booking?.service_name} size={48} />
        <div className="min-w-0 flex-1 leading-[1.35]">
          <strong>{change?.summary ?? booking?.service_name}</strong>
          <p className="text-[15px] text-grey">
            {change
              ? `Abhi ${day(change.old_start_at)}, ${time(change.old_start_at)}`
              : minutes > 0 && `Taqreeban ${minutes / 60} ghante`}
          </p>
        </div>
        <strong className="tabular-nums">{change ? change.reference : booking && rupees(booking.price)}</strong>
      </div>

      <div role="group" aria-label="Din" className="mt-5 mb-4 grid grid-cols-4 gap-1 rounded-[14px] bg-soft p-1">
        {days.map((option) => {
          const [name, number] = day(noon(option.date)).split(" ");
          const shut = !option.slots.length;
          const on = option.date === date;
          return (
            <button
              key={option.date}
              type="button"
              disabled={busy || shut}
              aria-pressed={on}
              aria-label={`${day(noon(option.date))}${shut ? ", band" : ""}`}
              onClick={() => setPicked({ date: option.date })}
              className={`flex min-h-[58px] flex-col items-center justify-center gap-px rounded-[10px] leading-tight disabled:cursor-default ${
                on ? "bg-white shadow-lift" : shut ? "text-faint" : "text-text"
              }`}
            >
              <span className="text-sm">{name}</span>
              <span className={`text-lg font-medium tabular-nums ${shut ? "line-through" : ""}`}>{number}</span>
            </button>
          );
        })}
      </div>
      <div role="group" aria-label="Waqt" className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {slots.map((slot) => (
          <Choice
            key={slot.start_at}
            on={slot.start_at === startAt}
            disabled={busy}
            onClick={() => setPicked({ date, startAt: slot.start_at })}
            className="min-h-12 px-0 font-medium tabular-nums"
          >
            {time(slot.start_at)}
          </Choice>
        ))}
      </div>
      <PartEnd note={note ?? hint}>
        <div className="flex flex-wrap justify-end gap-2 max-sm:flex-col-reverse">
          {booking && (
            <Button look="text" disabled={busy || looking} onClick={later}>
              Baad ke din
            </Button>
          )}
          <Button look="fill" disabled={busy || !startAt} onClick={() => onKeep(startAt)}>
            {when ? `${when} ${change ? "kar dein" : "rakhein"}` : "Waqt chunein"}
          </Button>
        </div>
      </PartEnd>
    </Part>
  );
}
