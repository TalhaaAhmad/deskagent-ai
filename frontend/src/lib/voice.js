"use client";

// Speaking and listening. The browser records and plays. ElevenLabs does the rest, through our server.

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { customer } from "@/lib/api";
import { recordingType } from "@/lib/recording";

const LONGEST = 60; // seconds of one recording
const SHORTEST = 400; // milliseconds. Anything shorter is a tap by mistake

const OFF = { listen: false, speak: false };
let asked = null;

/** Which buttons work: { listen, speak }. Both are off until the server has a key. */
export function useVoice() {
  const [voice, setVoice] = useState(OFF);
  useEffect(() => {
    let current = true;
    asked ??= customer.health().then(
      ({ voice }) => voice ?? OFF,
      () => {
        asked = null; // ask again on the next page
        return OFF;
      },
    );
    asked.then((found) => current && setVoice({ listen: found.listen && canRecord(), speak: found.speak }));
    return () => {
      current = false;
    };
  }, []);
  return voice;
}

const canRecord = () => Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder && kind());
const kind = () => recordingType((type) => MediaRecorder.isTypeSupported(type));

/**
 * The microphone. onDone gets the sound when the recording is finished, onProblem "blocked" or "none".
 * -> { state: "off", "asking" or "on", seconds, start, finish, cancel }
 */
export function useRecorder({ onDone, onProblem }) {
  const [state, setState] = useState("off");
  const [seconds, setSeconds] = useState(0);
  const recorder = useRef(null); // { media, stream, timer, keep }
  const wanted = useRef(0); // a new number for every start, so an old question for the microphone is dropped

  function close() {
    wanted.current += 1;
    const now = recorder.current;
    recorder.current = null;
    clearInterval(now?.timer);
    now?.stream.getTracks().forEach((track) => track.stop()); // also turns off the browser's red light
    return now;
  }

  async function start() {
    stopSound();
    const mine = (wanted.current += 1);
    setState("asking");
    setSeconds(0);
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    } catch (problem) {
      if (mine !== wanted.current) return;
      setState("off");
      onProblem(problem.name === "NotAllowedError" ? "blocked" : "none");
      return;
    }
    if (mine !== wanted.current) return stream.getTracks().forEach((track) => track.stop());

    const media = new MediaRecorder(stream, { mimeType: kind(), audioBitsPerSecond: 48000 });
    const parts = [];
    const began = Date.now();
    media.ondataavailable = (event) => event.data.size && parts.push(event.data);
    const timer = setInterval(() => {
      const passed = Math.floor((Date.now() - began) / 1000);
      setSeconds(passed);
      if (passed >= LONGEST) finish();
    }, 250);
    recorder.current = { media, stream, timer, parts, began };
    media.start();
    setState("on");
  }

  function finish() {
    const now = recorder.current;
    if (!now) return cancel();
    const { media, parts, began } = now;
    media.onstop = () => {
      if (Date.now() - began > SHORTEST && parts.length) onDone(new Blob(parts, { type: media.mimeType }));
    };
    media.stop();
    close();
    setState("off");
  }

  function cancel() {
    close();
    setState("off");
  }

  useEffect(() => () => void close(), []);
  return { state, seconds, start, finish, cancel };
}

// One player for the whole page, so two answers never talk at the same time.

const SILENT = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";
let player = null;
let playing = { id: null, state: "off" }; // state: off, loading or on
const listeners = new Set();

function tell(next) {
  playing = next;
  listeners.forEach((listener) => listener());
}

/** Phones only play sound that a tap started. So a tap plays silence, and the answer may follow later. */
export function allowSound() {
  if (player) return;
  player = new Audio(SILENT);
  player.play().catch(() => {});
}

export function stopSound() {
  if (playing.id === null) return;
  player?.pause();
  tell({ id: null, state: "off" });
}

/** Play what load() brings. A problem ends quietly when quiet, because nobody pressed anything. */
export async function playSound(id, load, { quiet = false } = {}) {
  allowSound();
  player.pause();
  const mine = { id, state: "loading" };
  tell(mine);
  let address = null;
  const done = () => {
    if (address) URL.revokeObjectURL(address);
    if (playing.id === id) tell({ id: null, state: "off" });
  };
  try {
    address = URL.createObjectURL(await load());
    if (playing !== mine) return URL.revokeObjectURL(address); // something else was pressed meanwhile
    player.src = address;
    player.onended = done;
    await player.play();
    if (playing === mine) tell({ id, state: "on" });
  } catch (problem) {
    if (playing !== mine) return;
    done();
    if (!quiet) throw problem;
  }
}

const OFFLINE = { id: null, state: "off" };

/** { id, state } of what is being read aloud. */
export const usePlaying = () =>
  useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => playing,
    () => OFFLINE,
  );
