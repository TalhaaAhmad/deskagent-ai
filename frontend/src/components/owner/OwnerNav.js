"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import Icon from "@/components/ui/Icon";
import { auth, goToSignIn, owner, OWNER_CHANGED } from "@/lib/api";

const COUNT_EVERY = 15000; // so a dangerous chat is noticed on any page

const PAGES = [
  ["/owner", "Today", "home"],
  ["/owner/assistant", "Assistant", "spark"],
  ["/owner/requests", "Requests", "list"],
  ["/owner/chats", "Chats", "chat"],
  ["/owner/catalogue", "Catalogue", "tag"],
  ["/owner/schedule", "Schedule", "calendar"],
];

export default function OwnerNav() {
  const path = usePathname();
  const [failed, setFailed] = useState(false); // signing out
  const [waiting, setWaiting] = useState({}); // how many need the owner, for each page

  useEffect(() => {
    let current = true;
    const count = () => {
      if (document.hidden) return;
      Promise.all([owner.requests({ limit: 1 }), owner.chats({ limit: 1 })])
        .then(([{ counts }, chats]) => {
          if (current) setWaiting({ Requests: counts.assign + counts.pack, Chats: chats.waiting });
        })
        .catch(() => {}); // the page itself shows the problem
    };
    count();
    const timer = setInterval(count, COUNT_EVERY);
    window.addEventListener(OWNER_CHANGED, count);
    return () => {
      current = false;
      clearInterval(timer);
      window.removeEventListener(OWNER_CHANGED, count);
    };
  }, [path]);

  async function signOut() {
    try {
      await auth.logout();
      goToSignIn({ comeBack: false });
    } catch {
      setFailed(true);
    }
  }

  return (
    <header className="flex flex-[1_1_212px] flex-col gap-[22px] bg-side px-4 py-[22px] text-white">
      <div className="flex items-center gap-3 px-1.5 text-[21px] font-extrabold">
        <span className="grid size-10 place-items-center rounded-[13px] bg-white text-brand">
          <Icon name="chat" size={24} />
        </span>
        DeskAgent
      </div>
      <nav aria-label="Main" className="flex flex-wrap gap-1.5">
        {PAGES.map(([href, name, icon]) => {
          const here = path === href;
          return (
            <Link
              key={href}
              href={href}
              aria-current={here ? "page" : undefined}
              className={`flex min-h-12 flex-[1_1_150px] items-center gap-3 rounded-xl px-3.5 font-semibold ${
                here ? "bg-white text-brand" : "text-side-ink"
              }`}
            >
              <Icon name={icon} />
              {name}
              {waiting[name] > 0 && (
                <span
                  className={`ml-auto min-w-6 rounded-xl px-1.5 py-0.5 text-center text-sm ${here ? "bg-soft" : "bg-side-count text-white"}`}
                >
                  {waiting[name]}
                  <span className="sr-only"> waiting</span>
                </span>
              )}
            </Link>
          );
        })}
      </nav>
      <button
        type="button"
        onClick={signOut}
        className="flex min-h-11 items-center gap-3 rounded-xl px-3.5 text-left text-side-ink"
      >
        <Icon name="leave" />
        {failed ? "Sign out failed. Try again" : "Sign out"}
      </button>
    </header>
  );
}
