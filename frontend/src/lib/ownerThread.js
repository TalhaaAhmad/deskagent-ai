// What the owner reads in a chat: the messages, when the AI stopped, and the requests that came out of it.

/** A message of the same answer may be saved just after the chat was handed over. */
const SAME_ANSWER = 5000;

/** -> [{ key, kind: "message" | "stopped" | "request", message?, request? }] */
export function ownerThread({ messages, requests, waiting_since: since }) {
  const items = messages.map((message) => ({ key: `m${message.id}`, kind: "message", message }));

  // A request goes where the chat last spoke of it. One from an earlier chat goes first.
  for (const request of [...requests].reverse()) {
    const item = { key: `r${request.id}`, kind: "request", request };
    const spoken = items.findLastIndex(
      ({ message }) => message?.sender === "system" && message.text.includes(` ${request.reference} `),
    );
    items.splice(spoken + 1, 0, item);
  }

  if (since) {
    const until = Date.parse(since) + SAME_ANSWER;
    const last = items.findLastIndex(({ message }) => message && Date.parse(message.created_at) <= until);
    items.splice(last + 1, 0, { key: "stopped", kind: "stopped" });
  }
  return items;
}
