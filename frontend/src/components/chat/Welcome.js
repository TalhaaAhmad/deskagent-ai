import AskBox from "@/components/ui/AskBox";
import Drawing from "@/components/ui/Drawing";
import Pill from "@/components/ui/Pill";
import { rupees } from "@/lib/format";

const QUESTIONS = [
  ["Part order karein", "Mujhe ek part order karna hai"],
  ["Waqt badlein", "Meri booking ka waqt badalna hai"],
  ["Visit fee kitni hai?", "Visit fee kitni hai?"],
];

/** Four services that show how much we do: two for ACs, and one of each other kind. */
function firstFour(services) {
  const kinds = Object.groupBy(services, (service) => service.skill);
  const mixed = [...(kinds.ac ?? []).slice(0, 2), ...["plumbing", "electrical", "geyser"].flatMap((kind) => kinds[kind]?.[0] ?? [])];
  return [...new Set([...mixed, ...services])].slice(0, 4);
}

/** The first screen. onAsk gets the words, as if the customer wrote them. */
export default function Welcome({ services, text, busy, notice, voice, onText, onAsk }) {
  return (
    <main className="flex min-h-0 flex-1 flex-col overflow-y-auto px-5 pt-6 pb-8">
      <div className="m-auto w-full max-w-[680px]">
        <h1 className="max-w-[9em] text-[34px] leading-[1.08] font-medium tracking-[-0.042em] text-balance sm:mx-auto sm:max-w-none sm:text-center sm:text-[46px]">
          Ghar mein kya theek karna hai?
        </h1>
        <p className="pt-3.5 pb-[26px] text-[17px] text-pretty text-grey sm:text-center">
          Bas masla likh{voice && " ya bol"} dein. Waqt aur qeemat yahin mil jayegi.
        </p>
        <AskBox
          size="big"
          label="Message likhein"
          sendLabel="Bhejein"
          placeholder="Jaise: AC thanda nahi"
          value={text}
          busy={busy}
          voice={voice}
          onChange={onText}
          onSend={onAsk}
        />
        {notice && <div className="pt-4">{notice}</div>}
        <div className="mt-6 grid gap-px overflow-hidden rounded-2xl border border-line bg-line sm:mt-[38px] sm:grid-cols-4">
          {firstFour(services).map((service) => (
            <button
              key={service.id}
              type="button"
              disabled={busy}
              onClick={() => onAsk(`${service.name} ke liye technician chahiye`)}
              className="flex items-center gap-3.5 bg-white px-4 py-3 text-left disabled:opacity-60 sm:flex-col sm:items-start sm:gap-[18px] sm:p-5"
            >
              <Drawing skill={service.skill} name={service.name} size={44} />
              <span className="flex min-w-0 flex-1 justify-between gap-2.5 sm:block">
                <strong className="block">{service.name}</strong>
                <span className="whitespace-nowrap text-grey tabular-nums">{rupees(service.price)}</span>
              </span>
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-2 pt-5 sm:justify-center">
          {QUESTIONS.map(([name, words]) => (
            <Pill key={name} disabled={busy} onClick={() => onAsk(words)}>
              {name}
            </Pill>
          ))}
        </div>
      </div>
    </main>
  );
}
