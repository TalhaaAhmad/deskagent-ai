"use client";

import { useEffect, useState } from "react";
import { useAfterAssistant } from "@/components/owner/Assistant";
import { AnswerForm, ProductForm, ServiceForm } from "@/components/owner/CatalogueForms";
import ItemTable from "@/components/owner/ItemTable";
import PageHeader from "@/components/owner/PageHeader";
import Split from "@/components/owner/Split";
import Tabs from "@/components/owner/Tabs";
import Button from "@/components/ui/Button";
import Drawing from "@/components/ui/Drawing";
import Icon from "@/components/ui/Icon";
import IconButton from "@/components/ui/IconButton";
import SearchField from "@/components/ui/SearchField";
import Switch from "@/components/ui/Switch";
import { owner } from "@/lib/api";
import { amount, hours, rupees } from "@/lib/format";
import { withItem } from "@/lib/forms";

const LOW_STOCK = 3;

/** The three lists: what they are called, their form, and how to save a change. */
const KINDS = {
  services: { name: "Services", add: "Add service", Form: ServiceForm, item: "service", edit: owner.editService },
  products: { name: "Products", add: "Add product", Form: ProductForm, item: "product", edit: owner.editProduct },
  answers: { name: "Answers", add: "Add answer", Form: AnswerForm, item: "answer", edit: owner.editFaq },
};

const titleOf = (item) => item.question ?? (item.size ? `${item.name}, ${item.size}` : item.name);
const noteOf = (item) => item.answer ?? item.other_names.join(", ");

function matches(item, search) {
  const words = search.trim().toLowerCase();
  return [titleOf(item), noteOf(item)].some((text) => text.toLowerCase().includes(words));
}

/** What a phone shows under the name, because it has no room for these columns. */
function small(kind, item) {
  if (kind === "services") return `${rupees(item.price)}, ${hours(item.duration_min)}`;
  if (kind === "products") return `${rupees(item.price)}${item.active ? "" : ", paused"}`;
  return null;
}

function columnsOf(kind, { saving, onEdit, onStock, onSwitch }) {
  const first = {
    name: { services: "Service", products: "Product", answers: "Customer asks" }[kind],
    width: { services: "52%", products: "42%", answers: "82%" }[kind],
    cell: (item) => (
      <button type="button" onClick={() => onEdit(item)} className="flex w-full items-center gap-3.5 rounded-lg text-left leading-[1.4]">
        {kind !== "answers" && <Drawing skill={item.skill} name={item.name} size={40} className="max-[359px]:hidden" />}
        <span className="min-w-0 flex-1">
          <strong className="block break-words">{titleOf(item)}</strong>
          <span className={`block break-words text-grey ${kind === "answers" ? "line-clamp-2" : ""}`}>{noteOf(item)}</span>
          {kind !== "answers" && <span className="block pt-0.5 sm:hidden">{small(kind, item)}</span>}
        </span>
      </button>
    ),
  };
  const price = { name: "Price, Rs", width: "14%", from: "sm", right: true, cell: (item) => amount(item.price) };
  const available = {
    name: "Available",
    width: "14%",
    // The stock is more useful on a phone, and the form has this too.
    from: kind === "products" ? "sm" : undefined,
    cell: (item) => (
      <Switch
        on={item.active}
        label={`${titleOf(item)}: ${kind === "answers" ? "the AI can use it" : "customers can get it"}`}
        disabled={saving}
        onClick={() => onSwitch(item)}
      />
    ),
  };
  if (kind === "answers") return [first, available];
  if (kind === "services") {
    return [first, { name: "Time", width: "20%", from: "sm", cell: (item) => hours(item.duration_min) }, price, available];
  }
  const stock = {
    name: "In stock",
    width: "28%",
    // + and - ask the server to add or take one, so an order that arrives meanwhile is never lost.
    cell: (item) => (
      <span className="-ml-3 flex flex-wrap items-center max-sm:justify-end">
        <span className="flex items-center">
          <IconButton icon="minus" size={18} label={`One ${item.name} less`} disabled={saving || !item.stock} onClick={() => onStock(item, -1)} />
          <span className={`min-w-[30px] text-center ${item.stock <= LOW_STOCK ? "text-warn" : ""}`}>{item.stock}</span>
          <IconButton icon="plus" size={18} label={`One ${item.name} more`} className="text-ink" disabled={saving} onClick={() => onStock(item, 1)} />
        </span>
        {item.stock <= LOW_STOCK && <span className="pl-1.5 whitespace-nowrap text-warn max-sm:pr-3">{item.stock ? "Low" : "None left"}</span>}
      </span>
    ),
  };
  return [first, stock, price, available];
}

export default function CataloguePage() {
  const [data, setData] = useState(null); // { services, products, answers }
  const [error, setError] = useState(null);
  const [kind, setKind] = useState("services");
  const [search, setSearch] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [editing, setEditing] = useState(null); // { item }. item is null for a new one
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState(null); // why a switch or a + didn't work

  useEffect(() => {
    let current = true;
    Promise.all([owner.services(), owner.products(), owner.faqs()])
      .then(
        ([services, products, answers]) =>
          current && setData({ services: services.items, products: products.items, answers: answers.items }),
      )
      .catch((problem) => current && setError(problem.message));
    return () => {
      current = false;
    };
  }, [attempt]);

  useAfterAssistant(() => {
    setEditing(null);
    setAttempt(attempt + 1);
  });

  const keep = (saved) => setData((old) => ({ ...old, [kind]: withItem(old[kind], saved) }));

  async function change(item, changes) {
    setSaving(true);
    setNotice(null);
    try {
      keep(await KINDS[kind].edit(item.id, changes));
    } catch (problem) {
      setNotice(problem.message);
      setAttempt(attempt + 1); // show what is true now
    }
    setSaving(false);
  }

  function choose(next) {
    setKind(next);
    setEditing(null);
    setNotice(null);
  }

  const { add, Form, item: name } = KINDS[kind];
  const items = data?.[kind].filter((item) => matches(item, search)) ?? [];
  const close = () => setEditing(null);
  const panel = editing && (
    <Form
      key={`${kind} ${editing.item?.id}`}
      {...{ [name]: editing.item }}
      onSaved={(saved) => {
        keep(saved);
        setNotice(null);
        close();
      }}
      onClose={close}
    />
  );
  return (
    <Split
      head={
        <>
          <PageHeader title="Catalogue" note="The AI only offers and quotes what is here.">
            <div className="flex flex-1 flex-wrap justify-end gap-2.5 max-sm:basis-full">
              <SearchField label="Search the catalogue" placeholder="Name or local word" value={search} onChange={setSearch} />
              <Button look="fill" disabled={!data} onClick={() => setEditing({ item: null })} className="max-sm:w-full">
                <Icon name="plus" size={18} />
                {add}
              </Button>
            </div>
          </PageHeader>
          <div className="pt-4 pb-[26px]">
            <Tabs
              label="Parts of the catalogue"
              tabs={Object.entries(KINDS).map(([key, { name }]) => ({ key, name, count: data?.[key].length }))}
              current={kind}
              onChange={choose}
            />
          </div>
        </>
      }
      panel={panel}
      back="Catalogue"
      onBack={close}
    >
      {error && (
        <div role="alert" className="flex flex-wrap items-center gap-4 pb-5">
          <p className="text-danger">{error}</p>
          <Button
            onClick={() => {
              setError(null);
              setAttempt(attempt + 1);
            }}
          >
            Try again
          </Button>
        </div>
      )}
      {!data && !error && <p className="text-grey">Loading the catalogue</p>}
      {notice && (
        <p role="alert" className="pb-4 text-danger">
          {notice}
        </p>
      )}
      {data && items.length > 0 && (
        <ItemTable
          label={KINDS[kind].name}
          columns={columnsOf(kind, {
            saving,
            onEdit: (item) => setEditing({ item }),
            onStock: (item, more) => change(item, { add_stock: more }),
            onSwitch: (item) => change(item, { active: !item.active }),
          })}
          items={items}
          current={editing?.item?.id}
        />
      )}
      {data && !items.length && <p className="text-grey">{data[kind].length ? "Nothing matches your search." : "Nothing here yet."}</p>}
    </Split>
  );
}
