"use client";

import { useEffect, useState } from "react";
import ItemTable from "@/components/owner/ItemTable";
import PageHeader from "@/components/owner/PageHeader";
import Button from "@/components/ui/Button";
import Chip from "@/components/ui/Chip";
import KindBadge from "@/components/ui/KindBadge";
import SearchField from "@/components/ui/SearchField";
import { owner } from "@/lib/api";
import { hours, rupees } from "@/lib/format";

const LOW_STOCK = 2;

function matches(item, search) {
  const words = search.trim().toLowerCase();
  return [item.name, ...item.other_names].some((name) => name.toLowerCase().includes(words));
}

function stock(item) {
  return (
    <span className="flex items-center gap-3.5">
      <strong className="min-w-6 text-lg">{item.stock}</strong>
      {item.stock <= LOW_STOCK && <span className="text-[15px] text-danger">{item.stock ? "Low" : "Sold out"}</span>}
    </span>
  );
}

const PRODUCT_COLUMNS = [
  {
    name: "Product",
    width: "46%",
    cell: (item) => (
      <span className="flex items-center gap-3 leading-snug">
        <KindBadge name={item.name} />
        <span className="min-w-0">
          <strong className="block">{item.size ? `${item.name}, ${item.size}` : item.name}</strong>
          <span className="text-[15px] text-grey">{item.other_names.join(", ")}</span>
        </span>
      </span>
    ),
  },
  { name: "In stock", width: "20%", cell: stock },
  { name: "Price", width: "16%", right: true, cell: (item) => <strong>{rupees(item.price)}</strong> },
  {
    name: "Status",
    width: "18%",
    cell: (item) => (item.active ? <Chip tone="good">On sale</Chip> : <Chip tone="off">Paused</Chip>),
  },
];

export default function CataloguePage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");
  const [attempt, setAttempt] = useState(0);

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
          <Section title="Services" all={data.services} found={found(data.services)}>
            {(services) => (
              <div className="grid grid-cols-[repeat(auto-fill,minmax(min(280px,100%),1fr))] gap-4">
                {services.map((service) => (
                  <ServiceCard key={service.id} service={service} />
                ))}
              </div>
            )}
          </Section>
          <Section title="Products" all={data.products} found={found(data.products)}>
            {(products) => <ItemTable label="Products" columns={PRODUCT_COLUMNS} items={products} />}
          </Section>
        </>
      )}
    </div>
  );
}

function Section({ title, all, found, children }) {
  return (
    <section className="pb-[30px]">
      <h2 className="pb-3.5 text-[19px] font-bold">{title}</h2>
      {found.length ? (
        children(found)
      ) : (
        <p className="text-grey">{all.length ? "Nothing matches your search." : "Nothing here yet."}</p>
      )}
    </section>
  );
}

function ServiceCard({ service }) {
  return (
    <article className="flex flex-col gap-3.5 rounded-[18px] border border-line bg-white p-[18px]">
      <div className="flex items-center justify-between">
        <KindBadge kind={service.skill} className="size-[50px]" />
        {service.active ? <Chip tone="good">Bookable</Chip> : <Chip tone="off">Paused</Chip>}
      </div>
      <div className="flex-1 leading-snug">
        <h3 className="text-lg font-bold">{service.name}</h3>
        <p className="text-[15px] text-grey">{service.other_names.join(", ")}</p>
      </div>
      <p>
        <strong className="text-xl">{rupees(service.price)}</strong>
        <span className="text-grey"> / {hours(service.duration_min)}</span>
      </p>
    </article>
  );
}
