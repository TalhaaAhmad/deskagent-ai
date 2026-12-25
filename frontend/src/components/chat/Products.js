"use client";

import { useState } from "react";
import Part, { PartEnd } from "@/components/chat/Part";
import Stepper from "@/components/chat/Stepper";
import Button from "@/components/ui/Button";
import Drawing from "@/components/ui/Drawing";
import { rupees } from "@/lib/format";

const MOST = 50;
const FEW = 4; // a longer list is for looking around

const about = ({ price, in_stock: inStock, left }) =>
  !inStock ? `${rupees(price)}, abhi khatam` : left ? `${rupees(price)}, sirf ${left} baqi` : rupees(price);

/** What is in the draft already. Otherwise one of the first, because the AI puts the best fit there. */
function startWith(products) {
  const counts = Object.fromEntries(products.map((product) => [product.id, product.quantity]));
  const best = products.find((product) => product.in_stock);
  return best && products.length <= FEW && products.every((product) => !product.quantity) ? { ...counts, [best.id]: 1 } : counts;
}

/** The products the AI chose, with price and stock from the server. onOrder gets [{ product, quantity }]. */
export default function Products({ products, busy, onOrder }) {
  const [counts, setCounts] = useState(() => startWith(products));
  const chosen = products.filter((product) => counts[product.id]).map((product) => ({ product, quantity: counts[product.id] }));
  return (
    <Part label="Parts" className="px-[18px] pt-1.5 pb-[18px] sm:px-[22px]">
      <ul>
        {products.map((product) => (
          <li key={product.id} className="flex items-center gap-3.5 border-b border-line py-3.5">
            <Drawing name={product.name} size={44} />
            <div className="min-w-0 flex-1 leading-[1.35]">
              <strong>{product.size ? `${product.name}, ${product.size}` : product.name}</strong>
              <p className="text-[15px] text-grey tabular-nums">{about(product)}</p>
            </div>
            <Stepper
              name={product.name}
              value={counts[product.id]}
              most={product.in_stock ? (product.left ?? MOST) : 0}
              busy={busy}
              onChange={(value) => setCounts({ ...counts, [product.id]: value })}
            />
          </li>
        ))}
      </ul>
      <PartEnd note="Total aage nazar aayega">
        <Button look="fill" disabled={busy || !chosen.length} onClick={() => onOrder(chosen)}>
          Order karein
        </Button>
      </PartEnd>
    </Part>
  );
}
