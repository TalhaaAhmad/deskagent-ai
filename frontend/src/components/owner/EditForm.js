"use client";

import { useEffect, useRef, useState } from "react";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";

/**
 * The page where the owner adds or edits one thing. It takes the place of the list it came from.
 * onSave gets the FormData and closes the form itself. When it fails, the form stays and shows the message.
 * children is a function that gets { errors, busy }. errors holds a message for each wrong field.
 */
export default function EditForm({ back, title, badge, onSave, onClose, children }) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);
  const heading = useRef(null);

  // The list disappeared, so start at the top, also for somebody who listens to the page.
  useEffect(() => {
    window.scrollTo(0, 0);
    heading.current?.focus();
  }, []);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      await onSave(new FormData(event.currentTarget));
    } catch (found) {
      setProblem(found);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="mx-auto max-w-[680px] px-5 pt-5 pb-9">
      <button
        type="button"
        onClick={onClose}
        className="inline-flex min-h-11 items-center gap-1.5 font-semibold text-brand"
      >
        <Icon name="back" size={20} />
        {back}
      </button>
      <div className="flex items-center gap-3.5 pt-2.5 pb-5">
        {badge}
        <h1 ref={heading} tabIndex={-1} className="min-w-0 text-[32px] leading-[1.15] font-extrabold tracking-tight break-words outline-none">
          {title}
        </h1>
      </div>
      <div className="flex flex-col gap-[18px] rounded-[18px] border border-line bg-white p-6">
        {children({ errors: problem?.fields ?? {}, busy })}
      </div>
      {problem && (
        <p role="alert" className="pt-4 whitespace-pre-line text-danger">
          {problem.message}
        </p>
      )}
      <div className="flex gap-3 pt-[18px]">
        <Button look="fill" type="submit" disabled={busy} className="min-h-[52px]">
          <Icon name="check" size={20} />
          {busy ? "Saving" : "Save"}
        </Button>
        <Button disabled={busy} onClick={onClose} className="min-h-[52px]">
          Discard
        </Button>
      </div>
    </form>
  );
}

/** Fields side by side, or below each other on a phone. */
export function Together({ children }) {
  return <div className="grid grid-cols-[repeat(auto-fit,minmax(min(150px,100%),1fr))] gap-3.5">{children}</div>;
}
