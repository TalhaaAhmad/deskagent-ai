"use client";

// Voice messages. The browser records and plays. ElevenLabs does the rest, through our server.

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { customer } from "@/lib/api";
import { barsOf, recordingType, wavOf } from "@/lib/recording";

export const BARS = 36; // in the picture of a sound

const LONGEST = 60; // seconds of one recording. The server takes no more either
const SHORTEST = 600; // milliseconds. Anything shorter is a tap by mistake

let asked = null;

/** Whether to show a microphone. Not until the server has a key, and never when this browser can't record. */
export function useMicrophone() {
  const [works, setWorks] = useState(false);
  useEffect(() => {
    let current = true;
    asked ??= customer.health().then(
      ({ voice }) => Boolean(voice?.listen),
      () => {
        asked = null; // ask again on the next page
        return false;
      },
    );
    asked.then((found) => current && setWorks(found && canRecord()));
    return () => {
      current = false;
    };
  }, []);
  return works;
}

const canRecord = () => Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder && kind());
const kind = () => recordingType((type) => MediaRecorder.isTypeSupported(type));

/** How loud the microphone is now, from 0 to 1. */
function meter(stream) {
  const context = new AudioContext();
  const analyser = context.createAnalyser();
  const samples = new Float32Array(analyser.fftSize);
  context.createMediaStreamSource(stream).connect(analyser);
  return {
    level() {
      analyser.getFloatTimeDomainData(samples);
      return Math.min(1, samples.reduce((loudest, sample) => Math.max(loudest, Math.abs(sample)), 0) * 1.6);
    },
    close: () => context.close(),
  };
}

const NOTHING = { state: "off", seconds: 0, levels: [] };

/**
 * The microphone. onDone gets the sound when it is sent, onProblem "blocked", "none" or "short".
 * -> { state: "off", "asking" or "on", seconds, levels, start, finish, cancel }
 */
export function useRecorder({ onDone, onProblem }) {
  const [now, setNow] = useState(NOTHING);
  const recorder = useRef(null); // { media, stream, ears, timer, parts, began }
  const wanted = useRef(0); // a new number for every start, so an old question for the microphone is dropped

  function close() {
    wanted.current += 1;
    const { stream, ears, timer } = recorder.current ?? {};
    recorder.current = null;
    clearInterval(timer);
    ears?.close();
    stream?.getTracks().forEach((track) => track.stop()); // also turns off the browser's red light
  }

  async function start() {
    stopSound();
    const mine = (wanted.current += 1);
    setNow({ ...NOTHING, state: "asking" });
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    } catch (problem) {
      if (mine !== wanted.current) return;
      setNow(NOTHING);
      onProblem(problem.name === "NotAllowedError" ? "blocked" : "none");
      return;
    }
    if (mine !== wanted.current) return stream.getTracks().forEach((track) => track.stop());

    const media = new MediaRecorder(stream, { mimeType: kind(), audioBitsPerSecond: 48000 });
    const ears = meter(stream);
    const parts = [];
    const began = Date.now();
    media.ondataavailable = (event) => event.data.size && parts.push(event.data);
    const timer = setInterval(() => {
      const seconds = Math.min(LONGEST, Math.floor((Date.now() - began) / 1000));
      if (seconds === LONGEST) {
        media.pause(); // it waits for the send button, because nothing is sent by itself
        clearInterval(timer);
      }
      setNow((old) => ({ state: "on", seconds, levels: [...old.levels, ears.level()].slice(-BARS) }));
    }, 100);
    recorder.current = { media, stream, ears, timer, parts, began };
    media.start();
    setNow({ ...NOTHING, state: "on" });
  }

  function finish() {
    const { media, parts, began } = recorder.current ?? {};
    if (!media) return cancel();
    const long = Date.now() - began > SHORTEST;
    media.onstop = () => (long && parts.length ? onDone(new Blob(parts, { type: media.mimeType })) : onProblem("short"));
    media.stop();
    cancel();
  }

  function cancel() {
    close();
    setNow(NOTHING);
  }

  useEffect(() => () => void close(), []);
  return { ...now, start, finish, cancel };
}

// The sounds of this page, ready to play. Kept, because a message is drawn many times.

const RATE = 24000; // enough for speech
const sounds = new Map(); // id -> a promise of { address, seconds, bars }

/** Recordings don't say how long they are, and some browsers can't jump in them. So every sound becomes a WAV. */
async function prepare(sound) {
  try {
    const decoded = await new OfflineAudioContext(1, 1, RATE).decodeAudioData(await sound.arrayBuffer());
    const samples = decoded.getChannelData(0);
    const address = URL.createObjectURL(new Blob([wavOf(samples, RATE)], { type: "audio/wav" }));
    return { address, seconds: decoded.duration, bars: barsOf(samples, BARS) };
  } catch {
    return { address: URL.createObjectURL(sound), seconds: 0, bars: Array(BARS).fill(0) }; // the player may still know it
  }
}

function open(id, load) {
  if (!sounds.has(id)) {
    const ready = load().then(prepare);
    ready.catch(() => sounds.delete(id)); // so the next try asks again
    sounds.set(id, ready);
  }
  return sounds.get(id);
}

/** A recording that was just made, so it isn't fetched from the server. */
export const keepSound = (id, sound) => void open(id, async () => sound);

export const hasSound = (id) => sounds.has(id);

/** When a conversation ends. */
export function forgetSounds() {
  stopSound();
  for (const ready of sounds.values()) ready.then(({ address }) => URL.revokeObjectURL(address), () => {});
  sounds.clear();
}

/** The sound of one message, once place is on the screen. -> { sound, failed, again } */
export function useSound(id, load, place) {
  const [found, setFound] = useState({ sound: null, failed: false });
  const newest = useRef(load);
  useEffect(() => {
    newest.current = load;
  });

  const look = useCallback(() => {
    setFound({ sound: null, failed: false });
    return open(id, newest.current).then(
      (sound) => setFound({ sound, failed: false }),
      () => setFound({ sound: null, failed: true }),
    );
  }, [id]);

  useEffect(() => {
    const seen = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      seen.disconnect();
      look();
    });
    seen.observe(place.current);
    return () => seen.disconnect();
  }, [look, place]);
  return { ...found, again: look };
}

// One player for the whole page, so two messages never talk at the same time.

const OFF = { id: null, on: false, at: 0 };
let player = null;
let playing = OFF; // at is in seconds
const listeners = new Set();

function tell(next) {
  playing = next;
  listeners.forEach((listener) => listener());
}

function choose(id, sound) {
  if (playing.id === id) return;
  player ??= new Audio();
  player.pause();
  player.src = sound.address;
  player.ontimeupdate = () => tell({ ...playing, at: player.currentTime });
  player.onpause = () => tell({ ...playing, on: false });
  player.onplay = () => tell({ ...playing, on: true });
  player.onended = () => tell(OFF);
  tell({ ...OFF, id });
}

/** Play it, or pause it when it plays. It fails when the browser refuses. */
export async function playOrPause(id, sound) {
  if (playing.id === id && playing.on) return player.pause();
  choose(id, sound);
  try {
    await player.play();
  } catch (problem) {
    if (problem.name === "AbortError") return; // something else was pressed meanwhile
    stopSound();
    throw problem;
  }
}

export function jumpTo(id, sound, seconds) {
  choose(id, sound);
  player.currentTime = seconds;
  tell({ ...playing, at: seconds });
}

export function stopSound() {
  if (playing.id === null) return;
  player.pause();
  tell(OFF);
}

const listenTo = (listener) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};

/** { on, at } of this message. Only the one that plays is drawn again and again. */
export const usePlaying = (id) =>
  useSyncExternalStore(
    listenTo,
    () => (playing.id === id ? playing : OFF),
    () => OFF,
  );
