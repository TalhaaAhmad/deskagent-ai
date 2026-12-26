"use client";

import { useRef, useState } from "react";
import Bars from "@/components/ui/Bars";
import Icon from "@/components/ui/Icon";
import { clock } from "@/lib/recording";
import { BARS, jumpTo, playOrPause, usePlaying, useSound } from "@/lib/voice";

const FLAT = Array(BARS).fill(0);

/**
 * A voice message to play, for inside a bubble. load brings the sound, and id tells the messages apart.
 * text is what is said in it. With withText it is always there. Otherwise a button shows it, and so does a missing sound.
 */
export default function VoiceNote({ id, load, text, words, withText = false }) {
  const place = useRef(null);
  const { sound, failed, again } = useSound(id, load, place);
  const { on, at } = usePlaying(id);
  const [open, setOpen] = useState(false);
  const [silent, setSilent] = useState(false); // the browser refused to play
  const seconds = sound?.seconds ?? 0;
  const loading = !sound && !failed;
  const shown = withText || open || failed;
  const label = loading ? words.loading : on ? words.pause : words.play;

  function press() {
    setSilent(false);
    if (failed) again();
    else playOrPause(id, sound).catch(() => setSilent(true));
  }

  return (
    <div ref={place} role="group" aria-label={words.message}>
      <div className="flex w-[244px] max-w-full items-center gap-3">
        <button
          type="button"
          aria-label={label}
          title={label}
          disabled={loading}
          onClick={press}
          className={`grid size-11 flex-none place-items-center rounded-full bg-ink text-white disabled:cursor-default ${loading ? "animate-wait" : ""}`}
        >
          <Icon name={on ? "pause" : "play"} />
        </button>
        <div className="min-w-0 flex-1">
          <div className="relative rounded has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ink">
            <Bars levels={sound?.bars ?? FLAT} className="text-idle" />
            {/* The part that was played, over the same bars. */}
            <div className="absolute inset-0 transition-[clip-path] duration-200 ease-linear" style={{ clipPath: `inset(0 ${100 - (seconds ? Math.min(1, at / seconds) * 100 : 0)}% 0 0)` }}>
              <Bars levels={sound?.bars ?? FLAT} className="text-ink" />
            </div>
            {seconds > 0 && (
              <input
                type="range"
                aria-label={words.place}
                aria-valuetext={`${clock(Math.floor(at))} / ${clock(Math.round(seconds))}`}
                min={0}
                max={seconds}
                step={0.1}
                value={at}
                onChange={(event) => jumpTo(id, sound, Number(event.target.value))}
                className="absolute inset-0 size-full cursor-pointer opacity-0"
              />
            )}
          </div>
          <span className="block text-[13px] leading-[1.3] text-grey tabular-nums">
            {seconds > 0 ? clock(on || at > 0 ? Math.floor(at) : Math.max(1, Math.round(seconds))) : "0:00"}
          </span>
        </div>
      </div>
      {(failed || silent) && (
        <p role="alert" className="pt-1.5 text-[15px] text-danger">
          {words.silent}
        </p>
      )}
      {text && !withText && !failed && (
        <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="-mb-1 py-1 text-[15px] text-grey underline decoration-field underline-offset-4">
          {open ? words.hideText : words.showText}
        </button>
      )}
      {text && shown && <p className="pt-1.5 break-words whitespace-pre-line text-pretty">{text}</p>}
    </div>
  );
}
