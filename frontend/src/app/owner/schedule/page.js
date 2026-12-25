"use client";

import { useEffect, useState } from "react";
import Avatar, { colours } from "@/components/owner/Avatar";
import PageHeader from "@/components/owner/PageHeader";
import { AnswerForm, TechnicianForm, TimeForm } from "@/components/owner/ScheduleForms";
import Button from "@/components/ui/Button";
import Chip from "@/components/ui/Chip";
import Icon from "@/components/ui/Icon";
import IconButton from "@/components/ui/IconButton";
import { owner } from "@/lib/api";
import { day, longDay, moveDate, noon, time } from "@/lib/format";
import { withItem } from "@/lib/forms";
import { dayOf, daysOf, hoursWords, mondayOf, offWords, timeOff } from "@/lib/schedule";
import { skillWords } from "@/lib/skills";

const today = () => new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Karachi" });

export default function SchedulePage() {
  const [monday, setMonday] = useState(null); // of the week on screen. null is this week
  const [team, setTeam] = useState(null);
  const [answers, setAnswers] = useState(null);
  const [week, setWeek] = useState(null); // { monday, entries }
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null); // why something couldn't be removed
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  const [form, setForm] = useState(null); // { kind: "time", "technician" or "answer", ... }

  useEffect(() => {
    let current = true;
    Promise.all([owner.technicians(), owner.faqs()])
      .then(([people, faqs]) => {
        if (!current) return;
        setTeam(people.items);
        setAnswers(faqs.items);
      })
      .catch((problem) => current && setError(problem.message));
    return () => {
      current = false;
    };
  }, [reload]);

  useEffect(() => {
    let current = true;
    const shown = monday ?? mondayOf(today());
    owner
      .availability(shown, moveDate(shown, 6))
      .then(({ items }) => current && setWeek({ monday: shown, entries: items }))
      .catch((problem) => current && setError(problem.message));
    return () => {
      current = false;
    };
  }, [monday, reload]);

  function refresh() {
    setError(null);
    setReload((n) => n + 1);
  }

  /** One line can stand for everybody, so it can hold several entries. */
  async function remove(group) {
    setBusy(true);
    setNotice(null);
    try {
      for (const entry of group) await owner.removeAvailability(entry.id);
    } catch (problem) {
      setNotice(problem.message);
    }
    setBusy(false);
    refresh();
  }

  const active = team?.filter((person) => person.active) ?? [];

  function close() {
    setForm(null);
    refresh(); // the time form may have saved a part
  }

  if (form?.kind === "time") {
    return <TimeForm team={active} start={form.start} onSaved={close} onClose={close} />;
  }
  if (form?.kind === "technician") {
    const areas = [...new Set(team.flatMap((person) => person.areas))].sort();
    const saved = (person, isNew) => {
      setTeam((old) => withItem(old, person));
      // A new technician has no working hours yet, so nobody could book them.
      if (isNew && person.active) setForm({ kind: "time", start: { who: person.id, date: today(), blocked: false } });
      else close();
    };
    return <TechnicianForm person={form.person} areas={areas} onSaved={saved} onClose={close} />;
  }
  if (form?.kind === "answer") {
    return <AnswerForm answer={form.answer} onSaved={close} onClose={close} />;
  }

  const openTime = (start) => setForm({ kind: "time", start: { date: today(), blocked: true, ...start } });

  return (
    <div className="px-4 pt-7 pb-10 sm:px-9">
      <PageHeader title="Schedule" note="Customers can book only the times shown here.">
        <div className="flex flex-wrap gap-2.5">
          <Button look="fill" className="min-h-[46px]" disabled={!active.length} onClick={() => openTime()}>
            <Icon name="plus" size={20} />
            Add time off
          </Button>
          <Button look="soft" className="min-h-[46px]" disabled={!team} onClick={() => setForm({ kind: "technician", person: null })}>
            <Icon name="person" size={20} />
            Add technician
          </Button>
        </div>
      </PageHeader>

      {error && (
        <div role="alert" className="flex flex-wrap items-center gap-4 pb-5">
          <p className="text-danger">{error}</p>
          <Button onClick={refresh}>Try again</Button>
        </div>
      )}
      {notice && (
        <p role="alert" className="pb-4 text-danger">
          {notice}
        </p>
      )}
      {!(team && week && answers) && !error && <p className="text-grey">Loading the schedule</p>}

      {team && week && (
        <Week
          week={week}
          team={team}
          onMove={(days) => setMonday(moveDate(week.monday, days))}
          onToday={() => setMonday(null)}
          onPerson={(person) => setForm({ kind: "technician", person })}
          onDay={(person, date, works) => openTime({ who: person.id, date, blocked: works })}
        />
      )}
      <div className="flex flex-wrap items-start gap-5 pt-5">
        {team && week && <TimeOff entries={week.entries} team={team} busy={busy} onRemove={remove} />}
        {answers && (
          <Answers
            answers={answers}
            onAdd={() => setForm({ kind: "answer", answer: null })}
            onOpen={(answer) => setForm({ kind: "answer", answer })}
          />
        )}
      </div>
    </div>
  );
}

function Week({ week: { monday, entries }, team, onMove, onToday, onPerson, onDay }) {
  const days = daysOf(monday, entries);
  const columns = { gridTemplateColumns: `180px repeat(${days.length}, minmax(0, 1fr))` };
  const isThisWeek = monday === mondayOf(today());
  const name = `Week of ${longDay(noon(monday)).split(" ").slice(1).join(" ")}`;
  return (
    <section aria-label={name}>
      <div className="flex flex-wrap items-center gap-2 pb-3.5">
        <h2 aria-live="polite" className="mr-auto text-[19px] font-bold">
          {name}
        </h2>
        <div className="flex gap-2">
          <IconButton icon="back" label="The week before" onClick={() => onMove(-7)} />
          <Button look="soft" className="min-h-11" disabled={isThisWeek} onClick={onToday}>
            This week
          </Button>
          <IconButton icon="forward" label="The week after" onClick={() => onMove(7)} />
        </div>
      </div>
      <div className="relative overflow-x-auto rounded-[18px] border border-line bg-white">
        <div role="table" aria-label={name} className="min-w-[900px] px-[18px] pt-2 pb-3.5">
          <div role="row" style={columns} className="grid gap-2.5 py-3">
            <span role="columnheader">
              <span className="sr-only">Technician</span>
            </span>
            {days.map((date) => (
              <strong
                key={date}
                role="columnheader"
                aria-current={date === today() ? "date" : undefined}
                className={`rounded-xl py-1.5 text-center ${date === today() ? "bg-brand text-white" : ""}`}
              >
                {day(noon(date)).split(" ").slice(0, 2).join(" ")}
              </strong>
            ))}
          </div>
          {team.map((person) => (
            <div key={person.id} role="row" style={columns} className="grid items-center gap-2.5 border-t border-line py-3">
              <div role="rowheader">
                <button
                  type="button"
                  onClick={() => onPerson(person)}
                  className="flex w-full items-center gap-3 rounded-xl text-left leading-tight"
                >
                  <Avatar id={person.id} name={person.name} />
                  <span className="min-w-0">
                    <strong className="block truncate">{person.name}</strong>
                    <span className="block text-sm text-grey">{person.active ? skillWords(person.skills) : "Paused"}</span>
                  </span>
                </button>
              </div>
              {days.map((date) => (
                <Day key={date} person={person} date={date} entries={entries} team={team} onOpen={onDay} />
              ))}
            </div>
          ))}
          {!team.length && <p className="border-t border-line py-4 text-grey">No technicians yet. Add the first one.</p>}
        </div>
      </div>
    </section>
  );
}

/** One box: coloured where the technician works. Pressing it opens the form for that day. */
function Day({ person, date, entries, team, onOpen }) {
  const { planned, opens, closes, spans } = dayOf(entries, person.id, date);
  const works = person.active && spans.length > 0;
  const closed = team.every((other) => !other.active || !dayOf(entries, other.id, date).spans.length);
  const words = works ? hoursWords(spans) : closed ? "Closed" : "Off";
  const full = works ? spans.map(({ start, end }) => `${time(start)} to ${time(end)}`).join(", ") : words;
  const share = (at) => `${((at - opens) / (closes - opens)) * 100}%`;
  return (
    <div role="cell">
      <button
        type="button"
        disabled={!person.active}
        aria-label={`${person.name}, ${day(noon(date))}: ${full}`}
        title={full}
        onClick={() => onOpen(person, date, planned)}
        className="relative block h-[50px] w-full overflow-hidden rounded-xl bg-off text-[15px] font-semibold whitespace-nowrap"
      >
        {works &&
          spans.map(({ start, end }) => (
            <span
              key={start}
              aria-hidden="true"
              style={{ left: share(start), width: `${((end - start) / (closes - opens)) * 100}%` }}
              className={`absolute inset-y-0 rounded-xl ${colours(person.id)}`}
            />
          ))}
        <span className={`relative ${works ? "" : "text-grey"}`}>{words}</span>
      </button>
    </div>
  );
}

function Panel({ title, action, className, children }) {
  return (
    <section className={`min-w-0 rounded-[18px] border border-line bg-white px-5 pt-5 pb-2 ${className}`}>
      <div className="flex min-h-11 items-center justify-between gap-3 pb-2.5">
        <h2 className="text-[19px] font-bold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

function TimeOff({ entries, team, busy, onRemove }) {
  const groups = timeOff(entries, team.filter((person) => person.active));
  const nameOf = (id) => team.find((person) => person.id === id)?.name;
  return (
    <Panel title="Time off" className="flex-[1_1_340px]">
      {!groups.length && <p className="border-t border-line py-3.5 text-grey">No time off this week.</p>}
      <ul>
        {groups.map((group) => {
          const [entry] = group;
          const who = group.length > 1 ? "Everyone" : nameOf(entry.technician_id);
          const [weekday, number] = day(entry.start_at).split(" ");
          return (
            <li key={entry.id} className="flex items-center gap-3 border-t border-line py-3">
              <span className="w-[52px] flex-none rounded-xl bg-soft py-1.5 text-center leading-[1.15] text-brand">
                <span className="text-[13px]">{weekday}</span>
                <strong className="block text-[19px]">{number}</strong>
              </span>
              <span className="min-w-0 flex-1 leading-snug">
                <strong className="block">{who}</strong>
                <span className="text-[15px] text-grey">{offWords(entry, entries)}</span>
              </span>
              <IconButton
                icon="close"
                look="plain"
                label={`Remove time off for ${who} on ${day(entry.start_at)}`}
                disabled={busy}
                onClick={() => onRemove(group)}
              />
            </li>
          );
        })}
      </ul>
    </Panel>
  );
}

function Answers({ answers, onAdd, onOpen }) {
  return (
    <Panel
      title="Answers the AI can give"
      className="flex-[1.3_1_380px]"
      action={
        <Button look="soft" className="min-h-11" onClick={onAdd}>
          <Icon name="plus" size={20} />
          Add
        </Button>
      }
    >
      {!answers.length && <p className="border-t border-line py-3.5 text-grey">No answers yet.</p>}
      <ul>
        {answers.map((answer) => (
          <li key={answer.id} className="border-t border-line">
            <button
              type="button"
              onClick={() => onOpen(answer)}
              className="flex w-full items-center gap-3 rounded-xl py-3 text-left leading-snug"
            >
              <span className="min-w-0 flex-1">
                <strong className="block">{answer.question}</strong>
                <span className="line-clamp-2 text-[15px] text-grey">{answer.answer}</span>
              </span>
              {!answer.active && <Chip tone="off">Off</Chip>}
              <span className="text-brand">
                <Icon name="forward" size={20} />
              </span>
            </button>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
