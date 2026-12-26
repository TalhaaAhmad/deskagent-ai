// What the chat shows, in order: the messages, what the AI did, and the parts it showed that are finished.

/** Taps that become one line with a check mark, and the tap that opens the part again. */
const FOLDED = {
  choose_slot: "change_time",
  details: "change_details",
  choose_products: "change_products",
};

/** Taps that only change the part on the screen, so the chat says nothing about them. */
const SILENT = new Set(["set_quantity", "change_time", "change_details", "change_products"]);

const mentions = (message, reference) => message.sender === "system" && message.text.includes(` ${reference} `);

/**
 * -> [{ key, kind, ... }]. kind is words (from the customer), folded, work, say, note, person, danger or booking.
 * request is the newest confirmed one. It is shown where the chat last spoke of it. canEdit: the draft is still open.
 * details is how the address was saved, because the server corrects its spelling.
 */
export function threadOf(messages, { request = null, canEdit = false, details = null } = {}) {
  const shownAt = request && messages.findLast((message) => mentions(message, request.reference))?.id;
  const items = [];
  const newest = {}; // the last line of each kind of tap can be changed
  // The first screen welcomes the customer, so the greeting isn't said again.
  const first = messages.findIndex((message) => message.sender !== "ai");
  for (const { id, sender, text, tap, work, card, voice } of first < 0 ? [] : messages.slice(first)) {
    const add = (kind, more) => items.push({ key: `${id}-${kind}`, id, kind, text, ...more });
    const spoken = voice ? { voice } : null;
    if (sender === "customer") {
      if (SILENT.has(tap)) continue;
      if (FOLDED[tap]) {
        add("folded", { edit: null });
        newest[tap] = items.at(-1);
      } else add("words", spoken);
    } else if (sender === "ai") {
      if (work) add("work", { text: work });
      if (card === "danger") add("danger");
      else add("say", spoken);
    } else if (sender === "person") add("person");
    else if (request && mentions(messages.find((m) => m.id === id), request.reference)) {
      add("work");
      if (id === shownAt) add("booking");
    } else add("note");
  }
  if (details && newest.details) newest.details.text = details;
  if (canEdit) for (const [tap, item] of Object.entries(newest)) item.edit = FOLDED[tap];
  return items;
}

/** Add messages from the server. A message we showed before it was saved is replaced by the saved one. */
export function merge(old, incoming) {
  const known = new Set(old.map((message) => message.id));
  const fresh = incoming.filter((message) => !known.has(message.id));
  const kept = old.filter(
    (message) => !(message.unsaved && fresh.some((saved) => saved.sender === "customer" && saved.text === message.text)),
  );
  return [...kept, ...fresh];
}

export const lastSavedId = (messages) => Math.max(0, ...messages.filter((m) => !m.unsaved).map((m) => m.id));

/** Which live part is under the messages now. The AI chose it, and the server's answer holds everything it needs. */
export function partOf({ state, days, draft, change, form, products = [], services = [], request, messages }) {
  if (state === "choosing_slot" && days.length) return "times";
  if (state === "reviewing" && draft) return "summary";
  if (state === "reviewing_change" && change) return "change";
  if (state === "confirmed") return request && messages.at(-1)?.card === "booking" ? "booking" : null;
  if (state !== "collecting") return null;
  if (form && draft) return "details";
  if (products.length) return "products";
  return services.length ? "services" : null;
}
