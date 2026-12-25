// Every call to the server. Pages use these functions and never call fetch themselves.
// The contract is docs/API.md. Endpoints that aren't built yet answer not_found.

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

async function request(method, path, { body, token } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers["X-Chat-Token"] = token;

  let response;
  try {
    response = await fetch(`/api${path}`, { method, headers, body: body && JSON.stringify(body) });
  } catch {
    throw new ApiError(0, null);
  }
  if (response.status === 401 && path.startsWith("/owner")) goToSignIn(); // the session ended
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) throw new ApiError(response.status, data);
  return data;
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
  sendMessage: (chat, message) => post(`/conversations/${chat.id}/messages`, message, { token: chat.token }),
  askForPerson: (chat) => post(`/conversations/${chat.id}/handover`, undefined, { token: chat.token }),
  confirmDraft: (chat, draftId, version) => post(`/drafts/${draftId}/confirm`, { version }, { token: chat.token }),
  confirmChange: (chat, changeId) => post(`/changes/${changeId}/confirm`, undefined, { token: chat.token }),
  catalogue: () => get("/catalogue"),
  slots: (serviceId, area, date) => get(`/slots${query({ service_id: serviceId, area, date })}`),
  createDraft: (chat, draft) => post(`/conversations/${chat.id}/drafts`, draft, { token: chat.token }),
};

export const auth = {
  login: (email, password) => post("/auth/login", { email, password }),
  logout: () => post("/auth/logout"),
  me: () => get("/auth/me"),
};

export const owner = {
  today: (date) => get(`/owner/today${query({ date })}`),

  requests: (filters) => get(`/owner/requests${query(filters)}`),
  request: (id) => get(`/owner/requests/${id}`),
  freeTechnicians: (id) => get(`/owner/requests/${id}/technicians`),
  assign: (id, technicianId, version) =>
    request("PUT", `/owner/requests/${id}/technician`, { body: { technician_id: technicianId, version } }),
  editRequest: (id, changes) => patch(`/owner/requests/${id}`, changes),
  setStatus: (id, status, version) => post(`/owner/requests/${id}/status`, { status, version }),
  pack: (id, version) => post(`/owner/requests/${id}/pack`, { version }),

  services: () => get("/owner/services"),
  addService: (service) => post("/owner/services", service),
  editService: (id, changes) => patch(`/owner/services/${id}`, changes),
  products: () => get("/owner/products"),
  addProduct: (product) => post("/owner/products", product),
  editProduct: (id, changes) => patch(`/owner/products/${id}`, changes),

  technicians: () => get("/owner/technicians"),
  addTechnician: (technician) => post("/owner/technicians", technician),
  editTechnician: (id, changes) => patch(`/owner/technicians/${id}`, changes),
  availability: (from, to) => get(`/owner/availability${query({ from, to })}`),
  addAvailability: (entry) => post("/owner/availability", entry),
  removeAvailability: (id) => request("DELETE", `/owner/availability/${id}`),
  faqs: () => get("/owner/faqs"),
  addFaq: (faq) => post("/owner/faqs", faq),
  editFaq: (id, changes) => patch(`/owner/faqs/${id}`, changes),

  chats: (filters) => get(`/owner/conversations${query(filters)}`),
  chat: (id, after) => get(`/owner/conversations/${id}${query({ after })}`),
  takeOver: (id) => post(`/owner/conversations/${id}/take-over`),
  giveBack: (id) => post(`/owner/conversations/${id}/give-back`),
  reply: (id, text) => post(`/owner/conversations/${id}/messages`, { text }),
};
