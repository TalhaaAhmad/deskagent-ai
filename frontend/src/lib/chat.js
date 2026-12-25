// The customer's chat, kept in this browser as { id, token }. The booking form uses the same one.

const SAVED_CHAT = "deskagent-chat";

export function savedChat() {
  try {
    return JSON.parse(localStorage.getItem(SAVED_CHAT));
  } catch {
    return null;
  }
}

export function saveChat({ id, token }) {
  localStorage.setItem(SAVED_CHAT, JSON.stringify({ id, token }));
}

export function forgetChat() {
  localStorage.removeItem(SAVED_CHAT);
}
