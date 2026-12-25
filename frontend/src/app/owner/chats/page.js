"use client";

import { Suspense, useEffect, useState } from "react";
import ChatList from "@/components/owner/ChatList";
import ChatThread from "@/components/owner/ChatThread";
import PageHeader from "@/components/owner/PageHeader";
import Button from "@/components/ui/Button";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { openFirst, useOpenId } from "@/lib/useOpenId";

const LOOK_EVERY = 3000;

export default function ChatsPage() {
  return (
    <Suspense>
      <Chats />
    </Suspense>
  );
}

/** ?id=11 opens that chat. Without it, the first one opens on a computer. A smaller screen shows the list first. */
function Chats() {
  const [openId, pick] = useOpenId();
  const [list, setList] = useState(null);
  const [chat, setChat] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null); // the page can't load
  const [problem, setProblem] = useState(null); // a button didn't work
  const [attempt, setAttempt] = useState(0);

  // Load now, then look for new messages until the page closes. The next look waits for the last one.
  // It stops while a button works, so an old answer never replaces a new one.
  useEffect(() => {
    if (busy) return;
    let current = true;
    let timer;
    async function look() {
      if (!document.hidden) {
        try {
          const [chats, opened] = await Promise.all([owner.chats(), openId && owner.chat(openId)]);
          if (!current) return;
          setList(chats);
          openFirst(chats.items);
          if (opened) setChat(opened);
          setError(null);
        } catch (failed) {
          if (!current) return;
          setError(failed.message);
        }
      }
      timer = setTimeout(look, LOOK_EVERY);
    }
    look();
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [openId, attempt, busy]);

  function open(id) {
    pick(id);
    setProblem(null);
  }

  /** Returns true when it worked. */
  async function run(call) {
    setBusy(true);
    setProblem(null);
    let worked = true;
    try {
      await call();
      setChat(await owner.chat(openId));
      setList(await owner.chats());
      window.dispatchEvent(new Event(OWNER_CHANGED));
    } catch (failed) {
      worked = false;
      setProblem(failed.message);
    }
    setBusy(false);
    return worked;
  }

  const retry = error && (
    <div role="alert" className="flex flex-wrap items-center gap-4 px-3.5 pb-5">
      <p className="text-danger">{error}</p>
      <Button onClick={() => setAttempt(attempt + 1)}>Try again</Button>
    </div>
  );
  const shown = chat?.id === openId ? chat : null;
  return (
    // The height of the screen. On a phone the bar at the bottom needs its part of it.
    <div className="lg:flex lg:h-dvh">
      <div className={`px-1.5 pt-[26px] pb-6 md:px-[26px] md:pt-10 lg:w-80 lg:flex-none lg:overflow-y-auto lg:[scrollbar-width:thin] lg:border-r lg:border-line lg:px-3.5 xl:w-[380px] ${openId ? "max-lg:hidden" : ""}`}>
        <div className="px-3.5 pb-5">
          <PageHeader title="Chats" />
        </div>
        {retry}
        {!list && !error && <p className="px-3.5 text-grey">Loading the chats</p>}
        {list && <ChatList chats={list.items} openId={openId} onOpen={open} />}
      </div>
      {openId && (
        <div className="flex h-[calc(100dvh-5rem)] min-w-0 flex-1 md:h-dvh">
          {shown ? (
            <ChatThread
              key={shown.id}
              chat={shown}
              busy={busy}
              error={problem ?? error}
              onBack={() => open(null)}
              onTakeOver={() => run(() => owner.takeOver(shown.id))}
              onGiveBack={() => run(() => owner.giveBack(shown.id))}
              onSend={(text) =>
                run(async () => {
                  if (shown.status !== "person") await owner.takeOver(shown.id);
                  await owner.reply(shown.id, text);
                })
              }
            />
          ) : (
            <div className="p-7">
              {error ? retry : <p className="text-grey">Loading the chat</p>}
              <Button className="lg:hidden" onClick={() => open(null)}>
                All chats
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
