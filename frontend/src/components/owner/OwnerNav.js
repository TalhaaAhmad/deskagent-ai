"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import Icon from "@/components/ui/Icon";
import Logo from "@/components/ui/Logo";
import { auth, goToSignIn, owner, OWNER_CHANGED } from "@/lib/api";
import { forgetEntries } from "@/lib/assistant";
import { BUSINESS } from "@/lib/brand";

const COUNT_EVERY = 15000; // so a dangerous chat is noticed on any page

const PAGES = [
  ["/owner", "Home", "home"],
  ["/owner/requests", "Requests", "list"],
  ["/owner/chats", "Chats", "chat"],
  ["/owner/catalogue", "Catalogue", "tag"],
  ["/owner/schedule", "Schedule", "calendar"],
];

export function SignOut({ className = "", labelClass = "" }) {
  const [failed, setFailed] = useState(false);
  const words = failed ? "Sign out failed. Try again" : "Sign out";

  async function signOut() {
    try {
      await auth.logout();
      forgetEntries();
      goToSignIn({ comeBack: false });
    } catch {
      setFailed(true);
    }
  }

  return (
    <button
      type="button"
      title={words}
      onClick={signOut}
      className={`flex min-h-[42px] items-center gap-[11px] rounded-[10px] text-left text-grey ${className}`}
    >
      <Icon name="leave" size={19} />
      <span className={labelClass}>{words}</span>
    </button>
  );
}

/** Beside the page on a computer, only icons on a tablet, and a bar at the bottom of a phone. */
export default function OwnerNav() {
  const path = usePathname();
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

  const counted = PAGES.map(([href, name, icon]) => ({ href, name, icon, here: path === href, waits: waiting[name] ?? 0 }));
  return (
    <>
      <header className="sticky top-0 hidden h-dvh flex-none flex-col gap-0.5 overflow-y-auto border-r border-line bg-side px-3 py-[22px] md:flex lg:w-56 lg:px-3.5">
        <p className="flex items-center gap-2.5 px-2.5 pb-5 text-[17px] font-medium tracking-[-0.02em]">
          <Logo />
          <span className="sr-only lg:not-sr-only">{BUSINESS}</span>
        </p>
        <nav aria-label="Main" className="flex flex-col gap-0.5">
          {counted.map(({ href, name, icon, here, waits }) => (
            <Link
              key={href}
              href={href}
              title={name}
              aria-current={here ? "page" : undefined}
              className={`relative flex min-h-[42px] items-center justify-center gap-[11px] rounded-[10px] px-3 lg:justify-start ${
                here ? "bg-here font-medium text-ink" : "text-text"
              }`}
            >
              <Icon name={icon} size={19} />
              <span className="sr-only flex-1 lg:not-sr-only">{name}</span>
              {waits > 0 && (
                <span className="absolute top-1 right-1.5 text-xs font-normal text-grey tabular-nums lg:static lg:text-[length:inherit]">
                  {waits}
                  <span className="sr-only"> waiting</span>
                </span>
              )}
            </Link>
          ))}
        </nav>
        <SignOut className="mt-[18px] justify-center px-3 lg:justify-start" labelClass="sr-only lg:not-sr-only" />
      </header>

      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-5 border-t border-line bg-white px-2 pt-1.5 pb-[max(10px,env(safe-area-inset-bottom))] md:hidden"
      >
        {counted.map(({ href, name, icon, here, waits }) => (
          <Link
            key={href}
            href={href}
            aria-current={here ? "page" : undefined}
            className={`relative flex min-h-[52px] flex-col items-center justify-center gap-[3px] text-[13px] ${
              here ? "font-medium text-ink" : "text-grey"
            }`}
          >
            <Icon name={icon} size={22} />
            {name}
            {waits > 0 && (
              <span className="absolute top-1 left-1/2 ml-3 min-w-[18px] rounded-full bg-ink px-1 text-center text-[11px] leading-[18px] font-medium text-white tabular-nums">
                {waits}
                <span className="sr-only"> waiting</span>
              </span>
            )}
          </Link>
        ))}
      </nav>
    </>
  );
}
