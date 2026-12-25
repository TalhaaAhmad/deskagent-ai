"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import ChatList from "@/components/owner/ChatList";
import ChatThread from "@/components/owner/ChatThread";
import CustomerCard from "@/components/owner/CustomerCard";
import PageHeader from "@/components/owner/PageHeader";
import Button from "@/components/ui/Button";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { openFirst, useOpenId } from "@/lib/useOpenId";

const LOOK_EVERY = 3000;

export default function ChatsPage() {
  return (
    <div className="px-4 pt-7 pb-10 sm:px-9">
      <PageHeader title="Chats" />
      <Suspense fallback={<p className="text-grey">Loading the chats</p>}>
        <Chats />
      </Suspense>
    </div>
  );
}

/** ?id=11 opens that chat. Without it, the first chat opens. */
function Chats() {
  const [openId, pick] = useOpenId();
  const [list, setList] = useState(null);
  const [chat, setChat] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null); // the page can't load
  const [problem, setProblem] = useState(null); // a button didn't work
  const [attempt, setAttempt] = useState(0);
  const thread = useRef(null);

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
    // On a phone the chat is below the list.
    requestAnimationFrame(() => thread.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }));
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

  if (!list) {
    return error ? <Failed message={error} onRetry={() => setAttempt(attempt + 1)} /> : <p className="text-grey">Loading the chats</p>;
  }
  if (!list.items.length && !openId) {
    return (
      <p className="rounded-[18px] border border-line bg-white px-5 py-[26px] text-grey">
        No chats yet. They appear here when a customer writes.
      </p>
    );
  }
  const shown = chat?.id === openId ? chat : null;
  return (
    <>
      {error && <Failed message={error} onRetry={() => setAttempt(attempt + 1)} />}
      <div className="flex flex-wrap overflow-hidden rounded-[18px] border border-line bg-white">
        <div className="max-h-[760px] min-w-0 flex-[1_1_250px] overflow-y-auto px-2.5 py-3.5">
          <ChatList chats={list.items} openId={openId} onOpen={open} />
        </div>
        <div ref={thread} className="flex min-w-0 flex-[999_1_690px] flex-wrap">
          {shown ? (
            <>
              <ChatThread
                key={shown.id}
                chat={shown}
                busy={busy}
                error={problem}
                onTakeOver={() => run(() => owner.takeOver(shown.id))}
                onGiveBack={() => run(() => owner.giveBack(shown.id))}
                onSend={(text) => run(() => owner.reply(shown.id, text))}
              />
              <CustomerCard chat={shown} />
            </>
          ) : (
            <p className="flex-1 bg-thread p-5 text-grey">Loading the chat</p>
          )}
        </div>
      </div>
    </>
  );
}

function Failed({ message, onRetry }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-4 pb-5">
      <p className="text-danger">{message}</p>
      <Button onClick={onRetry}>Try again</Button>
    </div>
  );
}
