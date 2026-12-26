"use client";

import { useState } from "react";
import Icon from "@/components/ui/Icon";
import { addWords, clock } from "@/lib/recording";
import { allowSound, useRecorder } from "@/lib/voice";

const SIZES = {
  normal: ["h-14 rounded-[18px] text-base", "top-1.5 right-1.5"],
  big: ["h-16 rounded-[20px] text-[17px]", "top-2.5 right-2.5"],
};

/**
 * Where somebody writes to the AI or to the team, or speaks. onSend gets the words. label is read aloud.
 * voice is { hear(sound) -> words, onSpoken, words }, or null for no microphone. words come from lib/voiceWords.js.
 * What was said goes into the box, so it can be checked before it is sent.
 */
export default function AskBox({ label, sendLabel, placeholder, value, onChange, onSend, busy, size = "normal", maxLength = 1000, autoFocus, voice = null }) {
  const [box, button] = SIZES[size];
  const [writing, setWriting] = useState(false); // the server writes down what was said
  const [problem, setProblem] = useState(null);
  const words = value.trim();
  const recorder = useRecorder({ onDone: hear, onProblem: (name) => setProblem(voice.words[name]) });
  const recording = recorder.state !== "off";
  const place = `absolute grid size-11 place-items-center rounded-[13px] disabled:cursor-default ${button}`;

  async function hear(sound) {
    setWriting(true);
    try {
      onChange(addWords(value, await voice.hear(sound)).slice(0, maxLength));
      voice.onSpoken?.();
    } catch (failed) {
      setProblem(failed.message);
    }
    setWriting(false);
  }

  function record() {
    allowSound(); // this tap also lets the answer be read aloud later
    setProblem(null);
    recorder.start();
  }

  if (recording) {
    return (
      <div role="group" aria-label={voice.words.recording} className={`relative flex w-full items-center gap-3 bg-white pr-16 pl-2 shadow-ask ${box}`}>
        <button type="button" aria-label={voice.words.cancel} title={voice.words.cancel} onClick={recorder.cancel} className="grid size-11 flex-none place-items-center rounded-full text-grey">
          <Icon name="close" />
        </button>
        <span aria-hidden="true" className="size-2.5 flex-none animate-wait rounded-full bg-danger" />
        <span role="status" className="min-w-0 flex-1 truncate">
          {recorder.state === "asking" ? voice.words.asking : voice.words.recording}
        </span>
        <span className="text-grey tabular-nums">
          {clock(recorder.seconds)}
        </span>
        <button type="button" autoFocus aria-label={voice.words.finish} title={voice.words.finish} disabled={recorder.state === "asking"} onClick={recorder.finish} className={`${place} bg-ink text-white disabled:opacity-40`}>
          <Icon name="check" />
        </button>
      </div>
    );
  }

  return (
    <div className="w-full">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (words && !busy && !writing) onSend(words);
        }}
        className="relative w-full"
      >
        <input
          aria-label={label}
          placeholder={writing ? voice.words.writing : placeholder}
          autoComplete="off"
          enterKeyHint="send"
          autoFocus={autoFocus}
          maxLength={maxLength}
          value={value}
          readOnly={writing}
          onChange={(event) => {
            setProblem(null);
            onChange(event.target.value);
          }}
          className={`block w-full bg-white pl-5 shadow-ask ${voice ? "pr-[7.25rem]" : "pr-16"} ${box}`}
        />
        {voice && (
          <button
            type="button"
            aria-label={voice.words.speak}
            title={voice.words.speak}
            disabled={busy || writing}
            onClick={record}
            className={`${place} mr-12 text-grey ${writing ? "animate-wait" : "disabled:opacity-40"}`}
          >
            <Icon name="mic" />
          </button>
        )}
        <button
          type="submit"
          aria-label={sendLabel}
          disabled={busy || writing}
          className={`${place} ${words && !busy && !writing ? "bg-ink text-white" : "bg-here text-grey"}`}
        >
          <Icon name="send" />
        </button>
      </form>
      {writing && <p role="status" className="sr-only">{voice.words.writing}</p>}
      {problem && !writing && (
        <p role="alert" className="pt-2 pl-1 text-[15px] text-danger">
          {problem}
        </p>
      )}
    </div>
  );
}
