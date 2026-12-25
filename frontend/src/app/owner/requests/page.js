"use client";

import { Suspense, useEffect, useState } from "react";
import { useAfterAssistant } from "@/components/owner/Assistant";
import ItemTable from "@/components/owner/ItemTable";
import PageHeader from "@/components/owner/PageHeader";
import RequestForm from "@/components/owner/RequestForm";
import RequestPanel from "@/components/owner/RequestPanel";
import Split from "@/components/owner/Split";
import Tabs from "@/components/owner/Tabs";
import Button from "@/components/ui/Button";
import Dot from "@/components/ui/Dot";
import Drawing from "@/components/ui/Drawing";
import SearchField from "@/components/ui/SearchField";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { amount, when } from "@/lib/format";
import { openFirst, useOpenId } from "@/lib/useOpenId";

const TYPING_PAUSE = 300;

/** The filters, with the server's name for each and how many it counts. */
const tabs = (counts) => [
  { key: "", name: "All", count: counts?.all },
  { key: "you", name: "Needs you", count: counts && counts.assign + counts.pack },
  { key: "finish", name: "Going ahead", count: counts?.finish },
  { key: "done", name: "Finished", count: counts?.done },
];

function status({ next_step: step, status: ended, technician }) {
  if (step === "assign") return <Dot tone="warn">No technician</Dot>;
  if (step === "pack") return <Dot tone="warn">To pack</Dot>;
  if (step === "finish") return <Dot tone="good">{technician ? `${technician.name} is going` : "Ready"}</Dot>;
  return <Dot tone="idle">{ended === "completed" ? "Finished" : "Cancelled"}</Dot>;
}

const moment = (item) => (item.start_at ? when(item.start_at) : "Delivery");

const columns = (open) => [
  {
    name: "Request",
    width: "42%",
    cell: (item) => (
      <button type="button" onClick={() => open(item.id)} className="flex w-full items-center gap-3.5 rounded-lg text-left leading-[1.4]">
        <Drawing skill={item.skill} name={item.summary} size={40} />
        <span className="min-w-0 flex-1">
          <strong className="block break-words">{item.summary}</strong>
          <span className="text-grey">
            {item.customer_name}, {item.reference}
          </span>
          {/* On a phone these have no columns of their own. */}
          <span className="flex flex-wrap justify-between gap-x-3 pt-1 sm:hidden">
            <span className="text-grey">{moment(item)}</span>
            {status(item)}
          </span>
        </span>
      </button>
    ),
  },
  { name: "When", width: "23%", from: "sm", cell: (item) => <span className="whitespace-nowrap">{moment(item)}</span> },
  { name: "Rs", width: "10%", from: "md", right: true, cell: (item) => amount(item.total) },
  { name: "Status", width: "25%", from: "sm", cell: status },
];

export default function RequestsPage() {
  return (
    <Suspense>
      <Requests />
    </Suspense>
  );
}

/** ?id=17 opens that request. */
function Requests() {
  const [openId, setOpenId] = useOpenId();
  const [step, setStep] = useState("");
  const [search, setSearch] = useState("");
  const [list, setList] = useState(null);
  const [error, setError] = useState(null);
  const [reload, setReload] = useState(0);
  const [editing, setEditing] = useState(null); // the request whose form is open

  useEffect(() => {
    let current = true;
    const timer = setTimeout(
      () =>
        owner
          .requests({ step, search: search.trim() })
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

  const [again, setAgain] = useState(0); // the open request loads again too
  useAfterAssistant(() => {
    refresh();
    setAgain((n) => n + 1);
  });

  function open(id) {
    setEditing(null);
    setOpenId(id);
    if (id) window.scrollTo({ top: 0 });
  }

  function closeForm() {
    setEditing(null);
    refresh(); // also after Discard: somebody else may have changed it
  }

  let panel = null;
  if (openId && editing?.id === openId) {
    const saved = () => {
      window.dispatchEvent(new Event(OWNER_CHANGED)); // it may need a technician again
      closeForm();
    };
    panel = <RequestForm key={editing.version} request={editing} onSaved={saved} onClose={closeForm} />;
  } else if (openId) panel = <RequestPanel key={`${openId} ${again}`} id={openId} onChange={refresh} onEdit={setEditing} />;

  return (
    <Split
      head={
        <>
          <PageHeader title="Requests">
            <SearchField label="Search requests" placeholder="Name, phone or number" value={search} onChange={setSearch} />
          </PageHeader>
          <div className="pt-4 pb-[26px]">
            <Tabs label="Which requests" tabs={tabs(list?.counts)} current={step} onChange={setStep} />
          </div>
        </>
      }
      panel={panel}
      back="Requests"
      onBack={() => open(null)}
    >
      {error && (
        <div role="alert" className="flex flex-wrap items-center gap-4 pb-5">
          <p className="text-danger">{error}</p>
          <Button onClick={refresh}>Try again</Button>
        </div>
      )}
      {!list && !error && <p className="text-grey">Loading the requests</p>}
      {list && (
        <>
          {list.items.length ? (
            <ItemTable label="Requests" columns={columns(open)} items={list.items} current={openId} />
          ) : (
            <p className="py-5 text-grey">
              {list.counts.all
                ? "Nothing matches. Try a name, a phone number or a request number."
                : "No requests yet. They appear here when a customer confirms."}
            </p>
          )}
          {list.total > list.items.length && (
            <p className="pt-3 text-grey">
              Showing the newest {list.items.length} of {list.total}. Search to find older ones.
            </p>
          )}
        </>
      )}
    </Split>
  );
}
