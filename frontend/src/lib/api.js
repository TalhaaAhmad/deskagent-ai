// Every call to the server. Pages use these functions and never call fetch themselves.
// The contract is docs/API.md. Endpoints that aren't built yet answer not_found.

import { readLines } from "./lines.js";

export class ApiError extends Error {
  /** code is for the program, message is safe to show, data is the whole response. */
  constructor(status, data) {
    super(data?.error?.message ?? "No connection to the server. Please try again.");
    this.status = status;
    this.code = data?.error?.code ?? "server_error";
    this.fields = data?.error?.fields ?? {};
    this.data = data;
  }
}

/** To /login, and back here afterwards unless comeBack is false. */
export function goToSignIn({ comeBack = true } = {}) {
  const here = encodeURIComponent(window.location.pathname + window.location.search);
  // Not the router: a completely new page leaves nothing about customers in the browser's memory.
  window.location.assign(comeBack ? `/login?next=${here}` : "/login");
}

/** The response itself. A missing connection is an ApiError with status 0. Goes to sign in when the session ended. */
async function call(method, path, { body, sound, token } = {}) {
  const headers = {};
  if (sound) headers["Content-Type"] = sound.type;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers["X-Chat-Token"] = token;

  try {
    const response = await fetch(`/api${path}`, { method, headers, body: sound ?? (body && JSON.stringify(body)) });
    if (response.status === 401 && path.startsWith("/owner")) goToSignIn();
    return response;
  } catch {
    throw new ApiError(0, null);
  }
}

async function request(method, path, options) {
  let response = await call(method, path, options);
  // The website lost its connection to the backend. Reading again is harmless, so try once more.
  if (method === "GET" && response.status === 500 && !isJson(response)) response = await call(method, path, options);
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) throw new ApiError(response.status, data);
  return data;
}

const isJson = (response) => response.headers.get("Content-Type")?.includes("json") ?? false;

/** Ask an AI. onStep hears in a few words what it is doing, until the reply is ready. */
async function askLive(path, options, onStep) {
  const response = await call("POST", path, options);
  if (!response.ok) throw new ApiError(response.status, await response.json().catch(() => null));
  try {
    for await (const line of readLines(response.body)) {
      if (line.reply) return line.reply;
      if (line.error) throw new ApiError(line.status, line);
      onStep(line.step);
    }
  } catch (problem) {
    if (problem instanceof ApiError) throw problem;
  }
  throw new ApiError(0, null); // the connection ended before the reply
}

/** A sound to play. */
async function sound(method, path, options) {
  const response = await call(method, path, options);
  if (!response.ok) throw new ApiError(response.status, await response.json().catch(() => null));
  return response.blob();
}

/** Turn { needs: "packing", search: "" } into "?needs=packing". */
function query(filters = {}) {
  const used = Object.entries(filters).filter(([, value]) => value !== undefined && value !== null && value !== "");
  return used.length ? `?${new URLSearchParams(used)}` : "";
}

const get = (path, options) => request("GET", path, options);
const post = (path, body, options) => request("POST", path, { body, ...options });
const patch = (path, body) => request("PATCH", path, { body });

/** Sent on window after the owner changes a request or a chat, so the menu can count again. */
export const OWNER_CHANGED = "deskagent:owner-changed";

// chat is { id, token }, from startChat. Keep it in the browser.
export const customer = {
  health: () => get("/health"),
  startChat: (channel = "web") => post("/conversations", { channel }),
  getChat: (chat, after) => get(`/conversations/${chat.id}${query({ after })}`, { token: chat.token }),
  sendMessage: (chat, message, onStep) =>
    askLive(`/conversations/${chat.id}/messages/live`, { body: message, token: chat.token }, onStep),
  // -> { recording_id, text }. The recording is in the chat once a message brings its id
  record: (chat, recorded) => request("POST", `/conversations/${chat.id}/voice`, { sound: recorded, token: chat.token }),
  sound: (chat, messageId) => sound("GET", `/conversations/${chat.id}/messages/${messageId}/sound`, { token: chat.token }),
  askForPerson: (chat) => post(`/conversations/${chat.id}/handover`, undefined, { token: chat.token }),
  confirmDraft: (chat, draftId, version) => post(`/drafts/${draftId}/confirm`, { version }, { token: chat.token }),
  // startAt: the new time, when the customer chooses it with this same button
  confirmChange: (chat, changeId, startAt = null) =>
    post(`/changes/${changeId}/confirm`, { start_at: startAt }, { token: chat.token }),
  catalogue: () => get("/catalogue"),
  slots: (serviceId, area, date) =>
    // free days from this date on, or from today
    get(`/slots${query({ service_id: serviceId, area, date })}`),
};

export const auth = {
  login: (email, password) => post("/auth/login", { email, password }),
  logout: () => post("/auth/logout"),
  me: () => get("/auth/me"),
};

export const owner = {
  today: (date) => get(`/owner/today${query({ date })}`),
  // page is { name, id }: what the owner has open
  ask: (messages, page, onStep) => askLive("/owner/assistant/live", { body: { messages, page } }, onStep),
  hear: async (recorded) => (await request("POST", "/owner/voice", { sound: recorded })).text,
  readAloud: (text) => sound("POST", "/owner/voice/speech", { body: { text } }),
  // plan is { steps, shown }, as the AI prepared it. This is the owner's yes to it
  approve: (plan) => post("/owner/assistant/approve", plan),
  prepared: () => get("/owner/assistant/prepared"),
  dropPrepared: (chatId) => request("DELETE", `/owner/assistant/prepared/${chatId}`),

  requests: (filters) => get(`/owner/requests${query(filters)}`),
  request: (id) => get(`/owner/requests/${id}`),
  freeTechnicians: (id) => get(`/owner/requests/${id}/technicians`),
  assign: (id, technicianId, version) =>
    request("PUT", `/owner/requests/${id}/technician`, { body: { technician_id: technicianId, version } }),
  editRequest: (id, changes) => patch(`/owner/requests/${id}`, changes),
  setStatus: (id, status, version) => post(`/owner/requests/${id}/status`, { status, version }),
  pack: (id, version) => post(`/owner/requests/${id}/pack`, { version }),

  services: () => get("/owner/services?limit=100"),
  addService: (service) => post("/owner/services", service),
  editService: (id, changes) => patch(`/owner/services/${id}`, changes),
  products: () => get("/owner/products?limit=100"),
  addProduct: (product) => post("/owner/products", product),
  editProduct: (id, changes) => patch(`/owner/products/${id}`, changes),

  technicians: () => get("/owner/technicians?limit=100"),
  addTechnician: (technician) => post("/owner/technicians", technician),
  editTechnician: (id, changes) => patch(`/owner/technicians/${id}`, changes),
  availability: (from, to) => get(`/owner/availability${query({ from, to })}`),
  setDays: (days) => request("PUT", "/owner/availability/days", { body: days }),
  faqs: () => get("/owner/faqs?limit=100"),
  addFaq: (faq) => post("/owner/faqs", faq),
  editFaq: (id, changes) => patch(`/owner/faqs/${id}`, changes),

  chats: (filters) => get(`/owner/conversations${query(filters)}`),
  chat: (id, after) => get(`/owner/conversations/${id}${query({ after })}`),
  sound: (id, messageId) => sound("GET", `/owner/conversations/${id}/messages/${messageId}/sound`),
  takeOver: (id) => post(`/owner/conversations/${id}/take-over`),
  giveBack: (id) => post(`/owner/conversations/${id}/give-back`),
  reply: (id, text) => post(`/owner/conversations/${id}/messages`, { text }),
};
