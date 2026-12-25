"use client";

import { useEffect, useRef, useState } from "react";
import Button from "@/components/ui/Button";
import IconButton from "@/components/ui/IconButton";
import Panel from "@/components/ui/Panel";

/**
 * The card in which the owner adds or edits one thing. picture is a Drawing or null.
 * onSave gets the FormData and closes the card itself. When it fails, the card stays and shows the message.
 * children is a function that gets { errors, busy }. errors holds a message for each wrong field.
 */
export default function EditForm({ title, picture, onSave, onClose, children }) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);
  const heading = useRef(null);

  // On a phone the list disappeared, so start at the top, also for somebody who listens to the page.
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    if (window.matchMedia("(max-width: 63.99rem)").matches) window.scrollTo(0, 0);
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
    <Panel as="form" onSubmit={submit} className="animate-in p-5 sm:p-6">
      <div className="flex items-center gap-4 pb-5">
        {picture}
        <h2 ref={heading} tabIndex={-1} className="min-w-0 flex-1 text-xl font-medium tracking-[-0.025em] break-words outline-none">
          {title}
        </h2>
        <IconButton icon="close" label="Close" disabled={busy} onClick={onClose} className="-mr-2.5 text-grey max-lg:hidden" />
      </div>
      <div className="flex flex-col gap-[18px]">{children({ errors: problem?.fields ?? {}, busy })}</div>
      {problem && (
        <p role="alert" className="pt-4 whitespace-pre-line text-danger">
          {problem.message}
        </p>
      )}
      <div className="flex gap-2 pt-[22px]">
        <Button look="fill" type="submit" disabled={busy} className="flex-1">
          {busy ? "Saving" : "Save"}
        </Button>
        <Button disabled={busy} onClick={onClose} className="flex-1">
          Discard
        </Button>
      </div>
    </Panel>
  );
}

/** Fields side by side, or below each other when there is no room. */
export function Together({ children }) {
  return <div className="grid grid-cols-[repeat(auto-fit,minmax(min(130px,100%),1fr))] gap-3">{children}</div>;
}
