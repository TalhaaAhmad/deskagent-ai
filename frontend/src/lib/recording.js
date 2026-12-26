// What a recording is called, and how its words go into the message box.

const TYPES = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"]; // the server knows these three

/** The first type this browser can record. Safari has mp4, and the others webm. */
export const recordingType = (supported) => TYPES.find(supported) ?? null;

/** 65 -> "1:05" */
export const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

/** What was said goes after what is already written. */
export const addWords = (written, said) => [written.trim(), said].filter(Boolean).join(" ");
