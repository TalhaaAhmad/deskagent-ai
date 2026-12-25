"use client";

import { useState } from "react";
import EditForm, { Together } from "@/components/owner/EditForm";
import Choice, { Check, Choices } from "@/components/ui/Choice";
import Field from "@/components/ui/Field";
import { owner } from "@/lib/api";
import { longDay, moveDate, noon } from "@/lib/format";
import { changes, words } from "@/lib/forms";
import { clock, hoursWords } from "@/lib/schedule";
import { SKILLS } from "@/lib/skills";

/** person is null for a new one. areas are the ones we visit now. onSaved gets the technician. */
export function TechnicianForm({ person, areas, onSaved, onClose }) {
  async function submit(data) {
    const values = {
      name: data.get("name").trim(),
      phone: data.get("phone").trim(),
      skills: data.getAll("skills"),
      areas: [...data.getAll("areas"), ...words(data.get("more_areas"))],
      active: data.has("active"),
    };
    if (!person) return onSaved(await owner.addTechnician(values));
    // The order of the ticks means nothing, so compare them sorted.
    const sorted = (item) => ({ ...item, skills: item.skills.toSorted(), areas: item.areas.toSorted() });
    const changed = changes(sorted(person), sorted(values));
    onSaved(Object.keys(changed).length ? await owner.editTechnician(person.id, changed) : person);
  }

  return (
    <EditForm title={person?.name ?? "New technician"} onSave={submit} onClose={onClose}>
      {({ errors }) => (
        <>
          <Field label="Name" name="name" required maxLength={60} defaultValue={person?.name} error={errors.name} />
          <Field label="Phone" name="phone" type="tel" required maxLength={20} defaultValue={person?.phone} error={errors.phone} />
          <Choices label="Can do" error={errors.skills && "Choose at least one."}>
            {Object.entries(SKILLS).map(([skill, name]) => (
              <Check key={skill} name="skills" value={skill} defaultChecked={person?.skills.includes(skill)}>
                {name}
              </Check>
            ))}
          </Choices>
          <Choices label="Goes to" error={errors.areas && "Choose at least one."}>
            {areas.map((area) => (
              <Check key={area} name="areas" value={area} defaultChecked={person?.areas.includes(area)}>
                {area}
              </Check>
            ))}
          </Choices>
          <Field label="A new area, if any" name="more_areas" maxLength={200} hint="Customers can choose it as soon as you save." />
          <Choices label="Status" error={errors.active}>
            <Check name="active" defaultChecked={person?.active ?? true}>
              Can be given visits
            </Check>
          </Choices>
        </>
      )}
    </EditForm>
  );
}

const HOURS = {
  day: ["Open 9 to 6", "09:00", "18:00"],
  morning: ["Morning only, 9 to 1", "09:00", "13:00"],
  afternoon: ["Afternoon only, 1 to 6", "13:00", "18:00"],
  off: ["Day off", null, null],
};

/** Which choice these hours are: a key of HOURS, "other", or null when the day has a gap. */
function choiceOf(spans) {
  if (!spans.length) return "off";
  if (spans.length > 1) return null;
  const [start, end] = [clock(spans[0].start), clock(spans[0].end)];
  return Object.keys(HOURS).find((key) => HOURS[key][1] === start && HOURS[key][2] === end) ?? "other";
}

/** The hours of one technician on one day, or of everyone, and also for the days after it. spans are the hours now. */
export function DayForm({ person, team, date, spans, onSaved, onClose }) {
  const isNew = person.isNew; // without any hours nobody could book them
  const [choice, setChoice] = useState(isNew ? "day" : choiceOf(spans));
  const [everyone, setEveryone] = useState(false);
  const [last, setLast] = useState(isNew ? moveDate(date, 27) : date);

  async function submit(data) {
    if (!choice) throw new Error("Choose the hours first.");
    const [, start, end] = HOURS[choice] ?? [null, data.get("start"), data.get("end")];
    await owner.setDays({
      technician_ids: everyone ? team.map((other) => other.id) : [person.id],
      first: date,
      last,
      hours: start ? { start, end } : null,
    });
    onSaved();
  }

  const [weekday, number] = longDay(noon(date)).split(" ");
  return (
    <EditForm title={`${person.name}, ${weekday} ${number}`} onSave={submit} onClose={onClose}>
      {({ errors }) => (
        <>
          <Choices label="Working hours" hint={choice ? null : `Now ${hoursWords(spans)}`} error={errors.start_at ?? errors.end ?? errors.end_at}>
            {Object.entries(HOURS).map(([key, [name]]) => (
              <Choice key={key} on={choice === key} onClick={() => setChoice(key)}>
                {name}
              </Choice>
            ))}
            <Choice on={choice === "other"} onClick={() => setChoice("other")}>
              Other hours
            </Choice>
          </Choices>
          {choice === "other" && (
            <Together>
              <Field label="From" name="start" type="time" step={1800} required defaultValue={spans.length ? clock(spans[0].start) : "09:00"} />
              <Field label="Until" name="end" type="time" step={1800} required defaultValue={spans.length ? clock(spans.at(-1).end) : "18:00"} />
            </Together>
          )}
          {team.length > 1 && (
            <Choices label="Change this for">
              <Choice on={!everyone} onClick={() => setEveryone(false)}>
                Only {person.name}
              </Choice>
              <Choice on={everyone} onClick={() => setEveryone(true)}>
                Everyone
              </Choice>
            </Choices>
          )}
          <Field
            label="Every day until"
            type="date"
            required
            min={date}
            value={last}
            onChange={(event) => setLast(event.target.value)}
            hint={last > date ? "Sundays stay as they are." : "Only this day."}
            error={errors.last}
          />
        </>
      )}
    </EditForm>
  );
}
