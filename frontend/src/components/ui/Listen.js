"use client";

import { useState } from "react";
import Icon from "@/components/ui/Icon";
import { ApiError } from "@/lib/api";
import { playSound, stopSound, usePlaying } from "@/lib/voice";

/** Reads one answer aloud, and stops it. id tells the answers apart, and load brings the sound. */
export default function Listen({ id, load, words }) {
  const playing = usePlaying();
  const [problem, setProblem] = useState(null);
  const state = playing.id === id ? playing.state : "off";
  const label = state === "off" ? words.listen : words.stop;

  function press() {
    setProblem(null);
    if (state !== "off") return stopSound();
    playSound(id, load).catch((failed) => setProblem(failed instanceof ApiError ? failed.message : words.silent));
  }

  return (
    <span className="flex items-center gap-2 text-grey">
      <button
        type="button"
        aria-label={label}
        title={label}
        onClick={press}
        className={`-my-1.5 -ml-3 grid size-11 flex-none place-items-center rounded-full ${state === "loading" ? "animate-wait" : ""} ${state === "on" ? "text-ink" : ""}`}
      >
        <Icon name={state === "off" ? "sound" : "stop"} size={19} />
      </button>
      {problem && (
        <span role="alert" className="text-[15px] text-danger">
          {problem}
        </span>
      )}
    </span>
  );
}
