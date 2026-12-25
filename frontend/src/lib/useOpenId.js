import { useSearchParams } from "next/navigation";

/**
 * Which row of a list is open, kept in the address as ?id=11, so other pages can link to it and a refresh keeps it.
 * Use it inside <Suspense>. Returns [id or null, open(id)]. open(null) closes it.
 */
export function useOpenId() {
  const id = Number(useSearchParams().get("id")) || null;
  return [id, openId];
}

export function openId(id) {
  window.history.replaceState(null, "", id ? `?id=${id}` : window.location.pathname);
}

/** Wide enough for a list with the open row beside it. The same as lg in Tailwind. */
export const isWide = () => window.matchMedia("(min-width: 64rem)").matches;

/**
 * Open the first row beside the list, unless the address already names one. Then the page doesn't jump when the list
 * changes. On a phone the open row covers the list, so there it waits for a tap.
 */
export function openFirst(items) {
  const asked = new URLSearchParams(window.location.search).get("id");
  if (!asked && items.length && isWide()) openId(items[0].id);
}
