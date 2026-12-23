"use client";

import { useEffect, useState } from "react";
import ItemTable from "@/components/owner/ItemTable";
import Button from "@/components/ui/Button";
import StatusDot from "@/components/ui/StatusDot";
import { owner } from "@/lib/api";
import { hours, rupees } from "@/lib/format";

const LOW_STOCK = 2;

function matches(item, search) {
  const words = search.trim().toLowerCase();
  return [item.name, ...item.other_names].some((name) => name.toLowerCase().includes(words));
}

function status(item) {
  if (!item.active) return <StatusDot dot="off">Paused</StatusDot>;
  if (item.stock === 0) return <StatusDot dot="todo">Out of stock</StatusDot>;
  if (item.stock <= LOW_STOCK) return <StatusDot dot="todo">Low stock</StatusDot>;
  return <StatusDot dot="ok">On sale</StatusDot>;
}

const NAMES = { name: "Customers also say", width: "34%", cell: (item) => item.other_names.join(", ") };
const PRICE = { name: "Price", width: "12%", right: true, cell: (item) => rupees(item.price) };
const STATUS = { name: "Status", width: "18%", cell: status };

const SERVICE_COLUMNS = [
  { name: "Service", width: "24%", cell: (item) => item.name },
  NAMES,
  { name: "Time", width: "12%", cell: (item) => hours(item.duration_min) },
  PRICE,
  STATUS,
];

const PRODUCT_COLUMNS = [
  { name: "Product", width: "24%", cell: (item) => (item.size ? `${item.name}, ${item.size}` : item.name) },
  NAMES,
  { name: "In stock", width: "12%", right: true, cell: (item) => item.stock },
  PRICE,
  STATUS,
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

  return (
    <div className="mx-auto max-w-[1360px] px-4 pt-7 pb-10 sm:px-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[34px] leading-tight font-bold">Catalogue</h1>
          <p className="pt-1.5 text-lg text-grey">The AI quotes only the prices and stock on this page.</p>
        </div>
        <input
          type="search"
          aria-label="Search catalogue"
          placeholder="Service, product or local name"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className="h-11 w-full max-w-[420px] rounded-lg border-[1.5px] border-field bg-white px-3.5"
        />
      </div>

      {error && (
        <div role="alert" className="flex flex-wrap items-center gap-4 pt-7">
          <p className="text-danger">{error}</p>
          <Button onClick={retry}>Try again</Button>
        </div>
      )}
      {!data && !error && <p className="pt-7 text-grey">Loading the catalogue</p>}
      {data && !error && (
        <>
          <Section title="Services" columns={SERVICE_COLUMNS} items={data.services} search={search} />
          <Section title="Products" columns={PRODUCT_COLUMNS} items={data.products} search={search} />
        </>
      )}
    </div>
  );
}

function Section({ title, columns, items, search }) {
  const found = items.filter((item) => matches(item, search));
  return (
    <section className="pt-7">
      <h2 className="pb-3 text-[21px] font-semibold">{title}</h2>
      {found.length ? (
        <ItemTable label={title} columns={columns} items={found} />
      ) : (
        <p className="text-grey">{items.length ? "Nothing matches your search." : "Nothing here yet."}</p>
      )}
    </section>
  );
}
