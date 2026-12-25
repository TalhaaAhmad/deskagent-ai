"use client";

import { Suspense, useEffect, useState } from "react";
import ItemTable from "@/components/owner/ItemTable";
import PageHeader from "@/components/owner/PageHeader";
import RequestForm from "@/components/owner/RequestForm";
import RequestPanel from "@/components/owner/RequestPanel";
import Button from "@/components/ui/Button";
import Chip from "@/components/ui/Chip";
import KindBadge from "@/components/ui/KindBadge";
import SearchField from "@/components/ui/SearchField";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { amount, when } from "@/lib/format";
import { openFirst, useOpenId } from "@/lib/useOpenId";

// The steps of docs/API.md, in the order the owner does them.
const STEPS = [
  ["all", "All"],
  ["assign", "Assign"],
  ["pack", "Pack"],
  ["finish", "Going ahead"],
  ["done", "Finished"],
];
const TYPING_PAUSE = 300;

function nextStep({ next_step: step, status, technician }) {
  if (step === "assign") return <Chip tone="warn">Assign technician</Chip>;
  if (step === "pack") return <Chip tone="part">Pack order</Chip>;
  if (step === "finish") return <Chip tone="good">{technician ? `${technician.name} is going` : "Ready"}</Chip>;
  return <Chip tone="off">{status === "completed" ? "Completed" : "Cancelled"}</Chip>;
}

const columns = (open) => [
  {
    name: "Request",
    width: "42%",
    cell: (item) => (
      <button
        type="button"
        onClick={() => open(item.id)}
        className="flex min-h-[46px] w-full items-center gap-3 rounded-lg text-left leading-snug"
      >
        <KindBadge kind={item.skill} name={item.summary} />
        <span className="min-w-0">
          <strong className="block">{item.summary}</strong>
          <span className="text-[15px] text-grey">
            {item.customer_name}, {item.reference}
          </span>
        </span>
      </button>
    ),
  },
  { name: "When", width: "22%", cell: (item) => <span className="whitespace-nowrap">{item.start_at ? when(item.start_at) : "Delivery"}</span> },
  { name: "Rs", width: "12%", right: true, cell: (item) => amount(item.total) },
  { name: "Next step", width: "24%", cell: nextStep },
];

export default function RequestsPage() {
  return (
    <Suspense>
      <Requests />
    </Suspense>
  );
}

/** ?id=17 opens that request. Without it, the first one opens. */
function Requests() {
  const [openId, setOpenId] = useOpenId();
  const [step, setStep] = useState("all");
  const [search, setSearch] = useState("");
  const [list, setList] = useState(null);
  const [error, setError] = useState(null);
  const [reload, setReload] = useState(0);
  const [editing, setEditing] = useState(null); // the request whose form is open

  useEffect(() => {
    let current = true;
    const filters = { step: step === "all" ? "" : step, search: search.trim() };
    const timer = setTimeout(
      () =>
        owner
          .requests(filters)
          .then((found) => {
            if (!current) return;
            setList(found);
            setError(null);
            openFirst(found.items);
          })
          .catch((problem) => current && setError(problem.message)),
      search ? TYPING_PAUSE : 0,
    );
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [step, search, reload]);

  const refresh = () => setReload((n) => n + 1);

  if (editing) {
    const close = () => {
      setEditing(null);
      refresh(); // also after Discard: somebody else may have changed it
    };
    const saved = () => {
      window.dispatchEvent(new Event(OWNER_CHANGED)); // it may need a technician again
      close();
    };
    return <RequestForm request={editing} onSaved={saved} onClose={close} />;
  }

  return (
    <div className="px-4 pt-7 pb-10 sm:px-9">
      <PageHeader title="Requests">
        <SearchField label="Search requests" placeholder="Name, phone or number" value={search} onChange={setSearch} />
      </PageHeader>
      <div className="flex flex-wrap gap-2 pb-[18px]">
        {STEPS.map(([key, name]) => (
          <button
            key={key}
            type="button"
            aria-pressed={key === step}
            onClick={() => setStep(key)}
            className={`flex min-h-11 items-center gap-2 rounded-full px-4 font-semibold ${
              key === step ? "bg-brand text-white" : "bg-soft text-brand"
            }`}
          >
            {name}
            {list && <span className="font-normal">{list.counts[key]}</span>}
          </button>
        ))}
      </div>

      {error && (
        <div role="alert" className="flex flex-wrap items-center gap-4 pb-5">
          <p className="text-danger">{error}</p>
          <Button onClick={refresh}>Try again</Button>
        </div>
      )}
      {!list && !error && <p className="text-grey">Loading the requests</p>}
      {list && (
        <div className="flex flex-wrap items-start gap-5">
          <div className="min-w-0 flex-[999_1_540px]">
            {list.items.length ? (
              <ItemTable label="Requests" columns={columns(setOpenId)} items={list.items} current={openId} />
            ) : (
              <p className="rounded-[18px] border border-line bg-white px-5 py-[26px] text-grey">
                {list.counts.all
                  ? "Nothing matches. Try another name or filter."
                  : "No requests yet. They appear here when a customer presses Confirm."}
              </p>
            )}
            {list.total > list.items.length && (
              <p className="pt-3 text-grey">
                Showing the newest {list.items.length} of {list.total}. Search to find older ones.
              </p>
            )}
          </div>
          {openId && (
            <div className="min-w-0 flex-[1_1_310px]">
              <RequestPanel key={openId} id={openId} onChange={refresh} onEdit={setEditing} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
