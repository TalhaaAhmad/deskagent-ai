import { useSearchParams } from "next/navigation";

/**
 * Which row of a list is open, kept in the address as ?id=11, so other pages can link to it and a refresh keeps it.
 * Use it inside <Suspense>. Returns [id or null, open(id)].
 */
export function useOpenId() {
  const id = Number(useSearchParams().get("id")) || null;
  return [id, openId];
}

export function openId(id) {
  window.history.replaceState(null, "", `?id=${id}`);
}

/** Open the first row, unless the address already names one. Then the page doesn't jump when the list changes. */
export function openFirst(items) {
  const asked = new URLSearchParams(window.location.search).get("id");
  if (!asked && items.length) openId(items[0].id);
}
