"use client";

import Link from "next/link";
import { useState } from "react";
import Done from "@/components/owner/Done";
import Button, { ButtonLink } from "@/components/ui/Button";
import Dot from "@/components/ui/Dot";
import Drawing from "@/components/ui/Drawing";
import IconButton from "@/components/ui/IconButton";
import Panel from "@/components/ui/Panel";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { hoursAround } from "@/lib/day";
import { amount, day, noon, rupees, time, when, whenInText } from "@/lib/format";

const LOW = 3;
const short = (at) => time(at).replace(":00", "");
const changed = () => window.dispatchEvent(new Event(OWNER_CHANGED));

/** What the owner's AI chose to show. Every fact comes from the server, and the buttons are the dashboard's own. */
export default function AnswerCard({ card }) {
  const { type } = card;
  if (type === "team") return <TeamCard team={card.team} />;
  if (type === "orders") return <OrdersCard orders={card.orders} />;
  if (type === "stock") return <StockCard products={card.stock} />;
  if (type === "requests") return <RequestsCard requests={card.requests} />;
  return <FiguresCard figures={card.figures} />;
}

/** Runs a button. Returns [busy, problem, run]. */
function useButton() {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);
  async function run(call) {
    setBusy(true);
    setProblem(null);
    try {
      await call();
      changed();
    } catch (found) {
      setProblem(found.message);
    }
    setBusy(false);
  }
  return [busy, problem, run];
}

function Problem({ children }) {
  return children ? (
    <p role="alert" className="pt-2 text-danger">
      {children}
    </p>
  ) : null;
}

/** One day of everybody, and the visits that nobody has. */
function TeamCard({ team }) {
  const { people, to_assign: open, opens_at: opens, closes_at: closes } = team;
  const span = hoursAround([opens, closes, ...people.flatMap(({ parts }) => parts.flatMap((part) => [part.start_at, part.end_at]))]);
  const place = (at) => ((Date.parse(at) - span.from) / (span.to - span.from)) * 100;
  return (
    <Panel className="animate-in px-[18px] py-5 @lg:px-[22px]">
      <h3 className="pb-3 text-sm text-grey">{day(noon(team.date))}</h3>
      {span ? (
        <>
          <ul className="@lg:hidden">
            {people.map((person) => (
              <li key={person.id} className="flex gap-3 border-t border-line py-2.5 leading-[1.4]">
                <span className="w-[76px] flex-none break-words">{person.name}</span>
                <span className="text-grey">{freeWords(person.parts)}</span>
              </li>
            ))}
          </ul>
          <div className="@max-lg:hidden">
            <div aria-hidden="true" className="relative ml-[84px] h-[26px] text-sm text-grey tabular-nums">
              {span.hours
                .filter((_, n) => n % 3 === 0)
                .map((hour) => (
                  <span key={hour} style={{ left: `${place(new Date(hour).toISOString())}%` }} className="absolute whitespace-nowrap">
                    {short(hour)}
                  </span>
                ))}
            </div>
            <ul>
              {people.map((person) => (
                <PersonRow key={person.id} person={person} closes={closes} place={place} />
              ))}
            </ul>
          </div>
        </>
      ) : (
        <p className="text-grey">Nobody works on this day.</p>
      )}
      {open.map((visit) => (
        <OpenVisit key={visit.id} visit={visit} />
      ))}
    </Panel>
  );
}

/** "Free 9 am to 3 pm, 4:30 pm to 6 pm": a phone has no room for the drawing. */
function freeWords(parts) {
  if (!parts.length) return "Off";
  const free = parts.filter((part) => !part.visit).map((part) => `${short(part.start_at)} to ${short(part.end_at)}`);
  return free.length ? `Free ${free.join(", ")}` : "Booked all day";
}

function PersonRow({ person: { name, parts }, closes, place }) {
  const last = parts.at(-1);
  const leaves = last && Date.parse(last.end_at) < Date.parse(closes);
  return (
    <li className="flex items-center py-[5px]">
      <span className="w-[84px] flex-none truncate pr-2">{name}</span>
      <div className="relative h-10 flex-1">
        {parts.map((part) => {
          const words = part.visit ?? (part === last ? `Free until ${short(part.end_at)}` : "Free");
          const left = place(part.start_at);
          return (
            <span
              key={part.start_at}
              title={`${words}, ${time(part.start_at)} to ${time(part.end_at)}`}
              style={{ left: `${left}%`, width: `calc(${place(part.end_at) - left}% - 3px)` }}
              className={`absolute inset-y-0 flex items-center rounded-lg px-2.5 text-sm ${
                part.visit ? "bg-busy text-text" : "ring-1 ring-frame ring-inset"
              }`}
            >
              <span className="truncate">{part.visit ? "Booked" : words}</span>
            </span>
          );
        })}
        {!parts.length && <span className="flex h-full items-center text-sm text-grey">Off</span>}
        {leaves && (
          <span style={{ left: `${place(last.end_at)}%` }} className="absolute inset-y-0 flex items-center pl-2.5 text-sm whitespace-nowrap text-grey">
            Leaves at {short(last.end_at)}
          </span>
        )}
      </div>
    </li>
  );
}

function OpenVisit({ visit }) {
  const [busy, problem, run] = useButton();
  const [sent, setSent] = useState(null); // { name, version }
  const at = time(visit.start_at);
  return (
    <div className="mt-3.5 border-t border-line pt-4">
      <div className="flex flex-wrap items-center gap-2.5">
        {sent ? (
          <Done
            busy={busy}
            onUndo={() =>
              run(async () => {
                const { version } = await owner.assign(visit.id, null, sent.version);
                visit.version = version;
                setSent(null);
              })
            }
          >
            {sent.name} is going to {visit.customer_name} at {at}
          </Done>
        ) : (
          <>
            <span className="flex-[1_1_240px]">
              {visit.customer_name} at {at} {visit.free.length ? "still has no technician." : "has no technician, and nobody is free then."}
            </span>
            {visit.free.slice(0, 3).map((person, n) => (
              <Button
                key={person.id}
                look={n ? "line" : "fill"}
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    const { version } = await owner.assign(visit.id, person.id, visit.version);
                    setSent({ name: person.name, version });
                  })
                }
              >
                Send {person.name}
              </Button>
            ))}
            {!visit.free.length && (
              <ButtonLink as={Link} href={`/owner/requests?id=${visit.id}`}>
                Open
              </ButtonLink>
            )}
          </>
        )}
      </div>
      <Problem>{problem}</Problem>
    </div>
  );
}

const list = "animate-in px-[18px] py-1 *:last:border-b-0 @lg:px-[22px]";
const row = "flex flex-wrap items-center gap-x-3.5 gap-y-2 border-b border-line py-3";

export function OrdersCard({ orders }) {
  if (!orders.length) return <p className="text-grey">Everything is packed.</p>;
  return (
    <Panel as="ul" className={list}>
      {orders.map((order) => (
        <Order key={order.id} order={order} />
      ))}
    </Panel>
  );
}

function Order({ order }) {
  const [busy, problem, run] = useButton();
  const [packed, setPacked] = useState(false);
  const button = (
    <Button
      disabled={busy}
      aria-label={`${order.parts} for ${order.customer_name} is packed`}
      onClick={() =>
        run(async () => {
          await owner.pack(order.id, order.version);
          setPacked(true);
        })
      }
    >
      Mark packed
    </Button>
  );
  return (
    <li className={row}>
      <Drawing name={order.parts} size={40} />
      <div className="min-w-0 flex-[1_1_160px] leading-[1.4]">
        <strong className="break-words">{order.parts}</strong>
        <p className="text-grey">
          {order.customer_name}, {order.reference}
          {order.start_at && `, for the visit ${whenInText(order.start_at)}`}
        </p>
        <Problem>{problem}</Problem>
      </div>
      {packed ? (
        <span>
          <Done>Packed</Done>
        </span>
      ) : (
        button
      )}
    </li>
  );
}

function StockCard({ products }) {
  return (
    <Panel as="ul" className={list}>
      {products.map((product) => (
        <Stock key={product.id} product={product} />
      ))}
    </Panel>
  );
}

function Stock({ product: first }) {
  const [product, setProduct] = useState(first);
  const [busy, problem, run] = useButton();
  const change = (more) => () => run(async () => setProduct(await owner.editProduct(product.id, { add_stock: more })));
  return (
    <li className={row}>
      <Drawing name={product.name} size={40} />
      <div className="min-w-0 flex-[1_1_160px] leading-[1.4]">
        <strong className="break-words">{product.size ? `${product.name}, ${product.size}` : product.name}</strong>
        <p className={product.stock <= LOW ? "text-warn" : "text-grey"}>{product.stock ? `${product.stock} in stock` : "None left"}</p>
        <Problem>{problem}</Problem>
      </div>
      <span className="-mx-1 flex items-center">
        <IconButton icon="minus" size={18} label={`One ${product.name} less`} disabled={busy || !product.stock} onClick={change(-1)} />
        <span className="min-w-[26px] text-center font-medium tabular-nums">{product.stock}</span>
        <IconButton icon="plus" size={18} label={`One ${product.name} more`} className="text-ink" disabled={busy} onClick={change(1)} />
      </span>
    </li>
  );
}

const STEPS = { assign: ["warn", "No technician"], pack: ["warn", "To pack"], finish: ["good", "Going ahead"], done: ["idle", "Finished"] };

function RequestsCard({ requests }) {
  return (
    <Panel as="ul" className={list}>
      {requests.map((request) => {
        const [tone, words] = STEPS[request.next_step];
        return (
          <li key={request.id} className="border-b border-line">
            <Link href={`/owner/requests?id=${request.id}`} className="flex flex-wrap items-center gap-x-3.5 gap-y-1 py-3">
              <Drawing skill={request.skill} name={request.summary} size={40} />
              <span className="min-w-0 flex-[1_1_160px] leading-[1.4]">
                <strong className="block break-words">{request.summary}</strong>
                <span className="text-grey">
                  {request.customer_name}, {request.start_at ? when(request.start_at) : "delivery"}
                </span>
              </span>
              <Dot tone={request.status === "cancelled" ? "idle" : tone}>{request.status === "cancelled" ? "Cancelled" : words}</Dot>
            </Link>
          </li>
        );
      })}
    </Panel>
  );
}

function FiguresCard({ figures }) {
  const { first, last, sales, completed, cancelled, best_services: services, best_products: products } = figures;
  const best = [
    ...services.map((service) => [service.name, `${service.visits} ${service.visits === 1 ? "visit" : "visits"}`, service.total]),
    ...products.map((product) => [product.name, `${product.sold} sold`, product.total]),
  ].sort((a, b) => b[2] - a[2]);
  return (
    <Panel className="animate-in px-[18px] py-5 @lg:px-[22px]">
      <h3 className="text-sm text-grey">
        {day(noon(first))}
        {last !== first && ` to ${day(noon(last))}`}
      </h3>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 py-4 @lg:grid-cols-3">
        <Figure name="Sold" value={rupees(sales.total)} note={`${sales.requests} requests`} />
        <Figure name="Finished" value={rupees(completed.total)} note={`${completed.requests} requests`} />
        <Figure name="Cancelled" value={rupees(cancelled.total)} note={`${cancelled.requests} requests`} />
      </dl>
      {best.length > 0 && (
        <table className="w-full border-t border-line">
          <caption className="sr-only">What sold best</caption>
          <tbody>
            {best.slice(0, 6).map(([name, count, total]) => (
              <tr key={name} className="border-b border-line last:border-b-0">
                <th scope="row" className="py-2.5 text-left font-normal">
                  {name}
                </th>
                <td className="px-3 py-2.5 whitespace-nowrap text-grey tabular-nums">{count}</td>
                <td className="py-2.5 text-right tabular-nums">{amount(total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

function Figure({ name, value, note }) {
  return (
    <div className="leading-[1.35]">
      <dt className="text-sm text-grey">{name}</dt>
      <dd className="text-[22px] font-medium tracking-[-0.025em] tabular-nums">{value}</dd>
      <dd className="text-sm text-grey">{note}</dd>
    </div>
  );
}
