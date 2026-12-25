"use client";

import { useEffect, useState } from "react";
import { ProductForm, ServiceForm } from "@/components/owner/CatalogueForms";
import ItemTable from "@/components/owner/ItemTable";
import PageHeader from "@/components/owner/PageHeader";
import Button from "@/components/ui/Button";
import Chip from "@/components/ui/Chip";
import Icon from "@/components/ui/Icon";
import IconButton from "@/components/ui/IconButton";
import KindBadge from "@/components/ui/KindBadge";
import SearchField from "@/components/ui/SearchField";
import Switch from "@/components/ui/Switch";
import { owner } from "@/lib/api";
import { hours, rupees } from "@/lib/format";
import { withItem } from "@/lib/forms";

const LOW_STOCK = 2;

function matches(item, search) {
  const words = search.trim().toLowerCase();
  return [item.name, ...item.other_names].some((name) => name.toLowerCase().includes(words));
}

/** + and - ask the server to add or take one, so an order that arrives meanwhile is never lost. */
const productColumns = ({ saving, onEdit, onStock }) => [
  {
    name: "Product",
    width: "44%",
    cell: (item) => (
      <span className="flex items-center gap-3 leading-snug">
        <KindBadge name={item.name} />
        <span className="min-w-0">
          <span className="flex flex-wrap items-center gap-2">
            <strong>{item.size ? `${item.name}, ${item.size}` : item.name}</strong>
            {!item.active && <Chip tone="off">Paused</Chip>}
          </span>
          <span className="text-[15px] text-grey">{item.other_names.join(", ")}</span>
        </span>
      </span>
    ),
  },
  {
    name: "In stock",
    width: "30%",
    cell: (item) => (
      <span className="flex items-center gap-2">
        <IconButton
          icon="minus"
          look="plain"
          label={`One ${item.name} less`}
          disabled={saving || !item.stock}
          onClick={() => onStock(item, -1)}
        />
        <strong className="min-w-[30px] text-center text-lg">{item.stock}</strong>
        <IconButton icon="plus" label={`One ${item.name} more`} disabled={saving} onClick={() => onStock(item, 1)} />
        {item.stock <= LOW_STOCK && (
          <span className="pl-1.5 text-[15px] whitespace-nowrap text-danger">{item.stock ? "Low" : "Sold out"}</span>
        )}
      </span>
    ),
  },
  {
    name: "Price",
    width: "16%",
    right: true,
    cell: (item) => <strong className="whitespace-nowrap">{rupees(item.price)}</strong>,
  },
  {
    name: "Edit",
    width: "10%",
    quiet: true,
    cell: (item) => (
      <IconButton icon="pencil" label={`Edit ${item.name}`} className="ml-auto" onClick={() => onEdit(item)} />
    ),
  },
];

export default function CataloguePage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [editing, setEditing] = useState(null); // { kind: "services" or "products", item }. item is null for a new one
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState(null); // why a switch or a + didn't work

  useEffect(() => {
    let current = true;
    Promise.all([owner.services(), owner.products()])
      .then(([services, products]) => current && setData({ services: services.items, products: products.items }))
      .catch((problem) => current && setError(problem.message));
    return () => {
      current = false;
    };
  }, [attempt]);

  function retry() {
    setError(null);
    setAttempt(attempt + 1);
  }

  function keep(kind, saved) {
    setData((old) => ({ ...old, [kind]: withItem(old[kind], saved) }));
  }

  async function change(kind, call) {
    setSaving(true);
    setNotice(null);
    try {
      keep(kind, await call());
    } catch (problem) {
      setNotice(problem.message);
      setAttempt(attempt + 1); // show what is true now
    }
    setSaving(false);
  }

  if (editing) {
    const { kind, item } = editing;
    const close = () => setEditing(null);
    const saved = (result) => {
      keep(kind, result);
      setNotice(null);
      close();
    };
    return kind === "services" ? (
      <ServiceForm service={item} onSaved={saved} onClose={close} />
    ) : (
      <ProductForm product={item} onSaved={saved} onClose={close} />
    );
  }

  const open = (kind) => (item) => setEditing({ kind, item });
  const columns = productColumns({
    saving,
    onEdit: open("products"),
    onStock: (item, more) => change("products", () => owner.editProduct(item.id, { add_stock: more })),
  });
  const found = (items) => items.filter((item) => matches(item, search));
  return (
    <div className="px-4 pt-7 pb-10 sm:px-9">
      <PageHeader title="Catalogue" note="The AI quotes only what you set here.">
        <SearchField label="Search catalogue" placeholder="Name or local word" value={search} onChange={setSearch} />
      </PageHeader>

      {error && (
        <div role="alert" className="flex flex-wrap items-center gap-4">
          <p className="text-danger">{error}</p>
          <Button onClick={retry}>Try again</Button>
        </div>
      )}
      {!data && !error && <p className="text-grey">Loading the catalogue</p>}
      {data && !error && (
        <>
          {notice && (
            <p role="alert" className="pb-4 text-danger">
              {notice}
            </p>
          )}
          <Section
            title="Services"
            add="Add service"
            onAdd={() => open("services")(null)}
            all={data.services}
            found={found(data.services)}
          >
            {(services) => (
              <div className="grid grid-cols-[repeat(auto-fill,minmax(min(280px,100%),1fr))] gap-4">
                {services.map((service) => (
                  <ServiceCard
                    key={service.id}
                    service={service}
                    saving={saving}
                    onEdit={() => open("services")(service)}
                    onSwitch={() =>
                      change("services", () => owner.editService(service.id, { active: !service.active }))
                    }
                  />
                ))}
              </div>
            )}
          </Section>
          <Section
            title="Products"
            add="Add product"
            onAdd={() => open("products")(null)}
            all={data.products}
            found={found(data.products)}
          >
            {(products) => <ItemTable label="Products" columns={columns} items={products} />}
          </Section>
        </>
      )}
    </div>
  );
}

function Section({ title, add, onAdd, all, found, children }) {
  return (
    <section className="pb-[30px]">
      <div className="flex items-center justify-between gap-3 pb-3.5">
        <h2 className="text-[19px] font-bold">{title}</h2>
        <Button look="fill" className="min-h-[46px]" onClick={onAdd}>
          <Icon name="plus" size={20} />
          {add}
        </Button>
      </div>
      {found.length ? (
        children(found)
      ) : (
        <p className="text-grey">{all.length ? "Nothing matches your search." : "Nothing here yet."}</p>
      )}
    </section>
  );
}

function ServiceCard({ service, saving, onEdit, onSwitch }) {
  return (
    <article className="flex flex-col gap-3.5 rounded-[18px] border border-line bg-white p-[18px]">
      <div className="flex items-center justify-between">
        <KindBadge kind={service.skill} className="size-[50px]" />
        <Switch
          on={service.active}
          label={`Customers can book ${service.name}`}
          disabled={saving}
          onClick={onSwitch}
        />
      </div>
      <div className="flex-1 leading-snug">
        <h3 className="text-lg font-bold">{service.name}</h3>
        <p className="text-[15px] text-grey">{service.other_names.join(", ")}</p>
      </div>
      <div className="flex items-center justify-between gap-3">
        <p>
          <strong className="text-xl">{rupees(service.price)}</strong>
          <span className="text-grey"> / {hours(service.duration_min)}</span>
        </p>
        <IconButton icon="pencil" label={`Edit ${service.name}`} onClick={onEdit} />
      </div>
    </article>
  );
}
