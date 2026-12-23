"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [
  ["/owner", "Today"],
  ["/owner/requests", "Requests"],
  ["/owner/chats", "Chats"],
  ["/owner/catalogue", "Catalogue"],
  ["/owner/schedule", "Schedule"],
];

export default function OwnerNav() {
  const path = usePathname();
  return (
    <header className="flex flex-wrap items-center gap-x-7 gap-y-2 bg-brand px-4 py-3 text-white sm:px-10">
      <div className="text-[22px] font-bold">DeskAgent</div>
      <nav aria-label="Main" className="flex flex-1 flex-wrap gap-1">
        {PAGES.map(([href, name]) => (
          <Link
            key={href}
            href={href}
            aria-current={path === href ? "page" : undefined}
            className="flex min-h-11 items-center rounded-lg px-3.5 font-semibold aria-[current=page]:bg-white aria-[current=page]:text-ink"
          >
            {name}
          </Link>
        ))}
      </nav>
    </header>
  );
}
