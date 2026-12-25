"use client";

import { useEffect, useState } from "react";
import { useAfterAssistant } from "@/components/owner/Assistant";
import PageHeader from "@/components/owner/PageHeader";
import { DayForm, TechnicianForm } from "@/components/owner/ScheduleForms";
import Split from "@/components/owner/Split";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import IconButton from "@/components/ui/IconButton";
import { owner } from "@/lib/api";
import { day, moveDate, noon, time } from "@/lib/format";
import { withItem } from "@/lib/forms";
import { dayOf, daysOf, hoursWords, mondayOf } from "@/lib/schedule";
import { skillWords } from "@/lib/skills";

const today = () => new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Karachi" });

export default function SchedulePage() {
  const [monday, setMonday] = useState(null); // of the week on screen. null is this week
  const [team, setTeam] = useState(null);
  const [week, setWeek] = useState(null); // { monday, entries }
  const [picked, setPicked] = useState(today); // the day a phone shows
  const [error, setError] = useState(null);
  const [reload, setReload] = useState(0);
  const [open, setOpen] = useState(null); // { person } for the technician's form, with date for the hours of a day

  useEffect(() => {
    let current = true;
    const shown = monday ?? mondayOf(today());
    Promise.all([owner.technicians(), owner.availability(shown, moveDate(shown, 6))])
      .then(([people, { items }]) => {
        if (!current) return;
        setTeam(people.items);
        setWeek({ monday: shown, entries: items });
        setError(null);
      })
      .catch((problem) => current && setError(problem.message));
    return () => {
      current = false;
    };
  }, [monday, reload]);

  const refresh = () => setReload((n) => n + 1);
  const close = () => setOpen(null);
  useAfterAssistant(() => {
    close();
    refresh();
  });

  function move(days) {
    const next = moveDate(week.monday, days);
    setMonday(next);
    setPicked(next);
    close();
  }

  let panel = null;
  if (open?.date) {
    const { person, date } = open;
    panel = (
      <DayForm
        key={`${person.id} ${date}`}
        person={person}
        team={team.filter((other) => other.active)}
        date={date}
        spans={dayOf(week.entries, person.id, date).spans}
        onSaved={() => {
          close();
          refresh();
        }}
        onClose={close}
      />
    );
  } else if (open) {
    const { person } = open;
    panel = (
      <TechnicianForm
        key={person?.id ?? "new"}
        person={person}
        areas={[...new Set(team.flatMap((other) => other.areas))].sort()}
        onSaved={(saved) => {
          setTeam((old) => withItem(old, saved));
          // A new technician has no working hours yet, so they come next.
          setOpen(!person && saved.active ? { person: { ...saved, isNew: true }, date: today() } : null);
          refresh();
        }}
        onClose={close}
      />
    );
  }

  return (
    <Split
      head={
        <div className="pb-6">
          <PageHeader title="Schedule" note="Tap a day to change it. Customers only see times that are open here.">
            <Button look="fill" disabled={!team} onClick={() => setOpen({ person: null })} className="max-sm:w-full">
              <Icon name="plus" size={18} />
              Add technician
            </Button>
          </PageHeader>
        </div>
      }
      panel={panel}
      back="Schedule"
      onBack={close}
    >
      {error && (
        <div role="alert" className="flex flex-wrap items-center gap-4 pb-5">
          <p className="text-danger">{error}</p>
          <Button onClick={refresh}>Try again</Button>
        </div>
      )}
      {!week && !error && <p className="text-grey">Loading the schedule</p>}
      {week && (
        <Week
          week={week}
          team={team}
          picked={picked}
          open={open}
          onPick={setPicked}
          onMove={move}
          onToday={() => {
            setMonday(null);
            setPicked(today());
          }}
          onPerson={(person) => setOpen({ person })}
          onDay={(person, date) => setOpen({ person, date })}
        />
      )}
    </Split>
  );
}

/** "21 to 26 Dec", or "28 Dec to 2 Jan" */
function weekName(days) {
  const [first, last] = [days[0], days.at(-1)].map((date) => day(noon(date)).split(" ").slice(1));
  return `${first[1] === last[1] ? first[0] : first.join(" ")} to ${last.join(" ")}`;
}

function Week({ week: { monday, entries }, team, picked, open, onPick, onMove, onToday, onPerson, onDay }) {
  const days = daysOf(monday, entries);
  const shown = days.includes(picked) ? picked : days[0];
  const columns = { gridTemplateColumns: `104px repeat(${days.length}, minmax(76px, 1fr))` };
  const isThisWeek = monday === mondayOf(today());
  const names = (date) => day(noon(date)).split(" ");
  return (
    <section aria-label="Working hours">
      <div className="flex items-center gap-1 pb-1">
        <h2 aria-live="polite" className="mr-auto text-[17px] font-medium tracking-[-0.015em]">
          {weekName(days)}
        </h2>
        {!isThisWeek && (
          <Button look="text" onClick={onToday}>
            This week
          </Button>
        )}
        <IconButton icon="back" label="The week before" onClick={() => onMove(-7)} />
        <IconButton icon="forward" label="The week after" onClick={() => onMove(7)} />
      </div>

      {/* A phone shows one day of everybody. */}
      <div className="md:hidden">
        <div role="group" aria-label="Day" className="flex gap-1 pb-3">
          {days.map((date) => (
            <button
              key={date}
              type="button"
              aria-pressed={date === shown}
              aria-label={date === today() ? `Today, ${day(noon(date))}` : day(noon(date))}
              onClick={() => onPick(date)}
              className={`min-w-0 flex-1 rounded-xl py-2 text-center leading-[1.3] ${date === shown ? "bg-ink text-white" : ""}`}
            >
              <span className={`block text-sm ${date === shown ? "" : "text-grey"}`}>{names(date)[0]}</span>
              <span className={`text-lg tabular-nums ${date === today() ? "font-semibold" : ""}`}>{names(date)[1]}</span>
            </button>
          ))}
        </div>
        <ul>
          {team.map((person) => (
            <li key={person.id} className="flex items-center gap-3 border-t border-line py-2.5">
              <Name person={person} onOpen={onPerson} />
              <Day person={person} date={shown} entries={entries} onOpen={onDay} className="w-[132px] flex-none" />
            </li>
          ))}
        </ul>
      </div>

      <div className="relative hidden overflow-x-auto pb-1 md:block">
        <div role="table" aria-label="Working hours" className="min-w-[600px]">
          <div role="row" style={columns} className="grid gap-[5px] pb-3">
            <span role="columnheader">
              <span className="sr-only">Technician</span>
            </span>
            {days.map((date) => {
              const now = date === today();
              return (
                <span key={date} role="columnheader" aria-current={now ? "date" : undefined} className={`pl-3 leading-[1.35] ${now ? "text-ink" : "text-grey"}`}>
                  <span className={`block text-sm ${now ? "font-medium" : ""}`}>{now ? "Today" : names(date)[0]}</span>
                  <span className="text-xl font-medium tracking-[-0.02em] tabular-nums">{names(date)[1]}</span>
                </span>
              );
            })}
          </div>
          {team.map((person) => (
            <div key={person.id} role="row" style={columns} className="grid items-center gap-[5px] border-t border-line py-1.5">
              <div role="rowheader">
                <Name person={person} onOpen={onPerson} />
              </div>
              {days.map((date) => (
                <div key={date} role="cell">
                  <Day person={person} date={date} entries={entries} onOpen={onDay} here={open?.date === date && open.person.id === person.id} className="w-full" />
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>
      {!team.length && <p className="border-t border-line py-4 text-grey">No technicians yet. Add the first one.</p>}
    </section>
  );
}

function Name({ person, onOpen }) {
  return (
    <button type="button" title={`Edit ${person.name}`} onClick={() => onOpen(person)} className="min-h-11 min-w-0 flex-1 rounded-lg text-left leading-[1.4]">
      <strong className="block truncate">{person.name}</strong>
      <span className="block text-sm break-words text-grey">{person.active ? skillWords(person.skills) : "Paused"}</span>
    </button>
  );
}

/** One box: grey where the technician works. Pressing it opens the hours of that day. here: it is open now. */
function Day({ person, date, entries, onOpen, here, className }) {
  const { opens, closes, spans } = dayOf(entries, person.id, date);
  const works = person.active && spans.length > 0;
  const words = works ? hoursWords(spans) : "Off";
  const full = works ? spans.map(({ start, end }) => `${time(start)} to ${time(end)}`).join(", ") : words;
  // The whole box is the usual day, 9 to 6, or longer when the technician works longer.
  const nine = Date.parse(`${date}T09:00:00+05:00`);
  const from = Math.min(opens, nine);
  const to = Math.max(closes, nine + 9 * 60 * 60 * 1000);
  const share = (at) => ((at - from) / (to - from)) * 100;
  return (
    <button
      type="button"
      disabled={!person.active}
      aria-pressed={here}
      aria-label={`${person.name}, ${day(noon(date))}: ${full}`}
      title={full}
      onClick={() => onOpen(person, date)}
      className={`relative block h-[60px] overflow-hidden rounded-[10px] bg-white px-3 text-left whitespace-nowrap ring-inset ${here ? "ring-[1.5px] ring-ink" : "ring-1 ring-edge"} ${className}`}
    >
      {works &&
        spans.map(({ start, end }) => (
          <span
            key={start}
            aria-hidden="true"
            style={{ left: `${share(start)}%`, width: `${share(end) - share(start)}%` }}
            className={`absolute bg-busy ${here ? "inset-y-[1.5px]" : "inset-y-0"}`}
          />
        ))}
      <span className={`relative block truncate ${works ? "" : "text-grey"}`}>{words}</span>
    </button>
  );
}
