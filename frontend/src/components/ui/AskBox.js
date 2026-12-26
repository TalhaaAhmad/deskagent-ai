"use client";

import { useState } from "react";
import Bars from "@/components/ui/Bars";
import Icon from "@/components/ui/Icon";
import { clock } from "@/lib/recording";
import { BARS, useRecorder } from "@/lib/voice";

const SIZES = {
  normal: ["h-14 rounded-[18px] text-base", "top-1.5 right-1.5"],
  big: ["h-16 rounded-[20px] text-[17px]", "top-2.5 right-2.5"],
};

/**
 * Where somebody writes to the AI or to the team, or records a voice message. label is read aloud.
 * onSend gets the words. voice is { onSend(sound), words }, or null for no microphone, with words from lib/voiceWords.js.
 * The microphone is where the send button is, as long as nothing is written.
 */
export default function AskBox({ label, sendLabel, placeholder, value, onChange, onSend, busy, size = "normal", maxLength = 1000, autoFocus, voice = null }) {
  const [box, button] = SIZES[size];
  const [problem, setProblem] = useState(null);
  const words = value.trim();
  const recorder = useRecorder({ onDone: (sound) => voice.onSend(sound), onProblem: (name) => setProblem(voice.words[name]) });
  const place = `absolute grid size-11 place-items-center rounded-[13px] disabled:cursor-default ${button}`;

  function record() {
    setProblem(null);
    recorder.start();
  }

  if (recorder.state !== "off") {
    const quiet = Array(BARS - recorder.levels.length).fill(0);
    return (
      <div role="group" aria-label={voice.words.recording} className={`relative flex w-full items-center gap-2.5 bg-white pr-16 pl-2 shadow-ask ${box}`}>
        <button type="button" aria-label={voice.words.cancel} title={voice.words.cancel} onClick={recorder.cancel} className="grid size-11 flex-none place-items-center rounded-full text-grey">
          <Icon name="bin" />
        </button>
        <span aria-hidden="true" className="size-2.5 flex-none animate-wait rounded-full bg-danger" />
        {recorder.state === "asking" ? (
          <span role="status" className="min-w-0 flex-1 truncate">
            {voice.words.asking}
          </span>
        ) : (
          <>
            <span className="w-9 flex-none tabular-nums">{clock(recorder.seconds)}</span>
            <Bars levels={[...quiet, ...recorder.levels]} className="min-w-0 flex-1 overflow-hidden text-grey" />
          </>
        )}
        <button
          type="button"
          autoFocus
          aria-label={voice.words.send}
          title={voice.words.send}
          disabled={busy || recorder.state === "asking"}
          onClick={recorder.finish}
          className={`${place} bg-ink text-white disabled:opacity-40`}
        >
          <Icon name="send" />
        </button>
      </div>
    );
  }

  return (
    <div className="w-full">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (words && !busy) onSend(words);
        }}
        className="relative w-full"
      >
        <input
          aria-label={label}
          placeholder={placeholder}
          autoComplete="off"
          enterKeyHint="send"
          autoFocus={autoFocus}
          maxLength={maxLength}
          value={value}
          onChange={(event) => {
            setProblem(null);
            onChange(event.target.value);
          }}
          className={`block w-full bg-white pr-16 pl-5 shadow-ask ${box}`}
        />
        {voice && !words ? (
          <button type="button" aria-label={voice.words.record} title={voice.words.record} disabled={busy} onClick={record} className={`${place} bg-ink text-white disabled:bg-here disabled:text-grey`}>
            <Icon name="mic" />
          </button>
        ) : (
          <button type="submit" aria-label={sendLabel} disabled={busy} className={`${place} ${words && !busy ? "bg-ink text-white" : "bg-here text-grey"}`}>
            <Icon name="send" />
          </button>
        )}
      </form>
      {problem && (
        <p role="alert" className="pt-2 pl-1 text-[15px] text-danger">
          {problem}
        </p>
      )}
    </div>
  );
}
