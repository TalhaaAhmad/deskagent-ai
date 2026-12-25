"use client";

import { useEffect, useRef, useState } from "react";
import Avatar from "@/components/owner/Avatar";
import EditForm, { Together } from "@/components/owner/EditForm";
import Check, { CheckGroup } from "@/components/ui/Check";
import Field from "@/components/ui/Field";
import Icon from "@/components/ui/Icon";
import IconButton from "@/components/ui/IconButton";
import { owner } from "@/lib/api";
import { day, noon, time } from "@/lib/format";
import { changes, words } from "@/lib/forms";
import { workingDates } from "@/lib/schedule";
import { SKILLS } from "@/lib/skills";

const EVERYONE = "everyone";
const MOST_DAYS = 31;

const badge = (icon, colours) => (
  <span className={`grid size-[52px] flex-none place-items-center rounded-[14px] ${colours}`}>
    <Icon name={icon} size={24} />
  </span>
);

/** person is null for a new one. areas are the ones we visit now. */
export function TechnicianForm({ person, areas, onSaved, onClose }) {
  async function submit(data) {
    const values = {
      name: data.get("name").trim(),
      phone: data.get("phone").trim(),
      skills: data.getAll("skills"),
      areas: [...data.getAll("areas"), ...words(data.get("more_areas"))],
      active: data.has("active"),
    };
    if (!person) return onSaved(await owner.addTechnician(values), true);
    // The order of the ticks means nothing, so compare them sorted.
    const sorted = (item) => ({ ...item, skills: item.skills.toSorted(), areas: item.areas.toSorted() });
    const changed = changes(sorted(person), sorted(values));
    onSaved(Object.keys(changed).length ? await owner.editTechnician(person.id, changed) : person, false);
  }

  return (
    <EditForm
      back="Schedule"
      title={person?.name ?? "New technician"}
      badge={
        person ? <Avatar id={person.id} name={person.name} className="size-[52px]" /> : badge("person", "bg-ac text-ac-ink")
      }
      onSave={submit}
      onClose={onClose}
    >
      {({ errors }) => (
        <>
          <Together>
            <Field label="Name" name="name" required maxLength={60} defaultValue={person?.name} error={errors.name} />
            <Field
              label="Phone"
              name="phone"
              type="tel"
              required
              maxLength={20}
              defaultValue={person?.phone}
              error={errors.phone}
            />
          </Together>
          <CheckGroup label="Skills" error={errors.skills && "Choose at least one."}>
            {Object.entries(SKILLS).map(([skill, name]) => (
              <Check key={skill} name="skills" value={skill} defaultChecked={person?.skills.includes(skill)}>
                {name}
              </Check>
            ))}
          </CheckGroup>
          <CheckGroup label="Areas" error={errors.areas && "Choose at least one."}>
            {areas.map((area) => (
              <Check key={area} name="areas" value={area} defaultChecked={person?.areas.includes(area)}>
                {area}
              </Check>
            ))}
          </CheckGroup>
          <Field
            label="A new area, if any"
            name="more_areas"
            maxLength={200}
            hint="Customers can choose it as soon as you save."
          />
          <CheckGroup label="Status" error={errors.active}>
            <Check name="active" defaultChecked={person?.active ?? true}>
              Can be given visits
            </Check>
          </CheckGroup>
        </>
      )}
    </EditForm>
  );
}

/** answer is null for a new one. */
export function AnswerForm({ answer, onSaved, onClose }) {
  async function submit(data) {
    const values = {
      question: data.get("question").trim(),
      answer: data.get("answer").trim(),
      active: data.has("active"),
    };
    if (!answer) return onSaved(await owner.addFaq(values));
    const changed = changes(answer, values);
    onSaved(Object.keys(changed).length ? await owner.editFaq(answer.id, changed) : answer);
  }

  return (
    <EditForm
      back="Schedule"
      title={answer?.question ?? "New answer"}
      badge={badge("chat", "bg-electrical text-electrical-ink")}
      onSave={submit}
      onClose={onClose}
    >
      {({ errors }) => (
        <>
          <Field
            label="Customer asks"
            name="question"
            required
            maxLength={200}
            defaultValue={answer?.question}
            error={errors.question}
          />
          <Field
            as="textarea"
            label="The AI answers"
            name="answer"
            rows={4}
            required
            maxLength={1000}
            defaultValue={answer?.answer}
            hint="Write it in English. The AI answers in the customer's language."
            error={errors.answer}
          />
          <CheckGroup label="Status" error={errors.active}>
            <Check name="active" defaultChecked={answer?.active ?? true}>
              The AI can use this
            </Check>
          </CheckGroup>
        </>
      )}
    </EditForm>
  );
}

const at = (date, clock) => `${date}T${clock}:00+05:00`;

/**
 * Time off, or working hours. start is { who, date, blocked } to begin with.
 * The server takes one entry at a time, so this sends one for each person, and for each day of working hours.
 */
export function TimeForm({ team, start, onSaved, onClose }) {
  const [blocked, setBlocked] = useState(start.blocked);
  const [who, setWho] = useState(String(start.who ?? team[0]?.id ?? ""));
  const [first, setFirst] = useState(start.date);
  const [last, setLast] = useState(start.date);
  const done = useRef(new Set()); // what was saved before another one failed, so it isn't sent again

  async function submit(data) {
    if (last < first) throw problem("Until can't be before From.", "end_at");
    const people = who === EVERYONE ? team : team.filter((person) => String(person.id) === who);
    const dates = blocked ? [first] : workingDates(first, last);
    if (dates.length > MOST_DAYS) throw problem(`Choose up to ${MOST_DAYS} days at a time.`, "end_at");
    const failed = [];
    for (const person of people) {
      for (const date of dates) {
        const entry = {
          technician_id: person.id,
          start_at: at(date, data.get("from")),
          end_at: at(blocked ? last : date, data.get("until")),
          blocked,
        };
        const key = JSON.stringify(entry);
        if (done.current.has(key)) continue;
        try {
          await owner.addAvailability(entry);
          done.current.add(key);
        } catch (found) {
          // A wrong time is wrong for everybody, and without a connection nothing else will work either.
          if (found.code === "invalid_input" || !found.status) throw found;
          failed.push(dates.length > 1 ? `${day(noon(date))}: ${found.message}` : found.message);
        }
      }
    }
    if (failed.length) {
      const some = done.current.size ? "The rest is saved. Not saved:\n" : "";
      throw problem(some + failed.join("\n"));
    }
    onSaved();
  }

  return (
    <EditForm
      back="Schedule"
      title="Hours and time off"
      badge={badge("calendar", "bg-ac text-ac-ink")}
      onSave={submit}
      onClose={onClose}
    >
      {({ errors, busy }) => (
        <>
          <CheckGroup label="Type">
            <Check type="radio" name="type" checked={blocked} onChange={() => setBlocked(true)}>
              Time off
            </Check>
            <Check type="radio" name="type" checked={!blocked} onChange={() => setBlocked(false)}>
              Working hours
            </Check>
          </CheckGroup>
          <Field as="select" label="Who" value={who} onChange={(event) => setWho(event.target.value)} error={errors.technician_id}>
            {team.map((person) => (
              <option key={person.id} value={person.id}>
                {person.name}
              </option>
            ))}
            {team.length > 1 && <option value={EVERYONE}>Everyone</option>}
          </Field>
          <Together>
            <Field
              label="From"
              type="date"
              required
              value={first}
              onChange={(event) => {
                setFirst(event.target.value);
                if (last < event.target.value) setLast(event.target.value);
              }}
            />
            <Field label="Time" name="from" type="time" required defaultValue="09:00" error={errors.start_at} />
          </Together>
          <Together>
            <Field label="Until" type="date" required min={first} value={last} onChange={(event) => setLast(event.target.value)} />
            <Field label="Time" name="until" type="time" required defaultValue="18:00" error={errors.end_at} />
          </Together>
          <p className="text-grey">
            {blocked
              ? "Move any visit already planned for this time first."
              : "These hours count for each day, without Sundays. For a Sunday, choose only that day."}
          </p>
          {who !== EVERYONE && first && <Planned key={`${who} ${first}`} technicianId={Number(who)} date={first} busy={busy} />}
        </>
      )}
    </EditForm>
  );
}

function problem(message, field) {
  return Object.assign(new Error(message), { fields: field ? { [field]: message } : {} });
}

/** What is already there on the first day. An entry can't be changed, only removed. */
function Planned({ technicianId, date, busy }) {
  const [entries, setEntries] = useState([]);
  const [removing, setRemoving] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let current = true;
    owner
      .availability(date, date)
      .then(({ items }) => current && setEntries(items.filter((entry) => entry.technician_id === technicianId)))
      .catch((found) => current && setError(found.message));
    return () => {
      current = false;
    };
  }, [technicianId, date]);

  async function remove(entry) {
    setRemoving(true);
    setError(null);
    try {
      await owner.removeAvailability(entry.id);
      setEntries((old) => old.filter((other) => other.id !== entry.id));
    } catch (found) {
      setError(found.message);
    }
    setRemoving(false);
  }

  if (!entries.length && !error) return null;
  return (
    <section aria-label="Already planned" className="border-t border-line pt-3.5">
      <h2 className="text-[15px] font-semibold">Already planned on {day(noon(date))}</h2>
      <ul>
        {entries.map((entry) => {
          const what = `${entry.blocked ? "Off" : "Works"}, ${time(entry.start_at)} to ${time(entry.end_at)}`;
          return (
            <li key={entry.id} className="flex items-center justify-between gap-3 pt-2">
              {what}
              <IconButton
                icon="close"
                look="plain"
                label={`Remove: ${what}`}
                disabled={busy || removing}
                onClick={() => remove(entry)}
              />
            </li>
          );
        })}
      </ul>
      {error && (
        <p role="alert" className="pt-2 text-danger">
          {error}
        </p>
      )}
    </section>
  );
}
