// The conversation with the owner's AI: what the server gets, and what stays in the browser until it is closed.

const KEY = "deskagent.assistant";
const SENT = 40; // the newest messages the AI gets
const LONGEST = 8000; // letters in one message
const DONE = "The owner approved the plan, and it is done"; // the same words as in backend/app/agent/owner.py

const SHOWN = {
  team: "The team's day was shown as it was then, with buttons to assign the open visits. The owner may have used them.",
  orders: "The orders to pack were shown, each with its button. The owner may have used them.",
  stock: "These products were shown with their stock. The owner may have corrected it.",
  requests: "These requests were shown.",
  figures: "The figures were shown.",
};

/** Which entry has the plan that waits for a yes. Only the newest one can, because a new plan replaces the one before. */
export function waitingPlan(entries) {
  const index = entries.findLastIndex((entry) => entry.plan);
  return index >= 0 && !entries[index].result ? index : -1;
}

function planNote({ plan, result }, waits) {
  const titles = plan.shown.map((step) => step.title).join("; ");
  if (result === "done") return `${DONE}: ${titles}`;
  if (result === "no") return `The owner said no to this plan. Nothing of it was done: ${titles}`;
  if (!waits) return `This plan was replaced by a newer one. Nothing of it was done: ${titles}`;
  return `This plan is shown and waits for the owner's yes. Nothing of it is done yet: ${JSON.stringify(plan.steps)}`;
}

/** The conversation as the AI gets it, with what was shown and what happened to every plan. */
export function forServer(entries) {
  const waiting = waitingPlan(entries);
  return entries
    .flatMap((entry, index) => {
      const { sender, text, card, plan } = entry;
      const notes = [card && SHOWN[card.type], plan && planNote(entry, index === waiting)].filter(Boolean);
      return [{ sender, text }, ...(notes.length ? [{ sender: "app", text: notes.join("\n").slice(0, LONGEST) }] : [])];
    })
    .slice(-SENT);
}

const YES = new Set("yes yeah yep ok okay haan han haa ji jee theek thik sahi correct right confirm approved sure bilkul perfect ہاں جی ٹھیک".split(" "));
const WITH_YES = new Set("do it please plz go ahead hai he h kar karo do den dein de is that all good thanks shukriya ہے کر دو دیں".split(" "));

/** A clear yes and nothing else. Anything more, such as "yes, but at 5", is for the AI. */
export function isYes(text) {
  const words = text.toLowerCase().match(/[\p{L}\p{M}\d]+/gu) ?? [];
  return !/[?؟]/.test(text) && words.length > 0 && words.length <= 6 && words.some((word) => YES.has(word)) && words.every((word) => YES.has(word) || WITH_YES.has(word));
}

const ASK = ["Who is free tomorrow?", "What needs packing?", "What is running low?", "How much did we sell this week?"];
const DO = ["Add a technician", "Book a visit for someone who called", "Give everyone next Friday off"];
const ON_PAGE = {
  chats: ["Prepare the best next step for this customer", "Offer this customer a booking"],
  requests: ["Send somebody to this visit", "Move this visit to another time"],
};

/** What to start with. page is { name, id }, the page the owner has open. */
export function ideas(page) {
  const here = page.id ? (ON_PAGE[page.name] ?? []) : [];
  return { here, ask: here.length ? ASK.slice(0, 2) : ASK, act: DO };
}

/** The page the owner has open, and what is open on it, from the address. */
export function pageOf(pathname, search) {
  const name = pathname.split("/")[2] || "home";
  return { name, id: Number(new URLSearchParams(search).get("id")) || null };
}

// It lives as long as the browser's tab, also while the owner goes to another page or refreshes.

export function savedEntries() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY)) ?? [];
  } catch {
    return [];
  }
}

export function saveEntries(entries) {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(entries.slice(-SENT)));
  } catch {
    // A full or closed storage only means that a refresh starts a new conversation.
  }
}

/** Also when signing out: it holds names of customers. */
export function forgetEntries() {
  try {
    sessionStorage.removeItem(KEY);
  } catch {
    // nothing was kept then
  }
}
