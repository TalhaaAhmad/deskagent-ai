// Turning what is typed in a form into what the API takes.

/** "Capacitor, kapasitor,," -> ["Capacitor", "kapasitor"] */
export function words(text) {
  return text
    .split(",")
    .map((word) => word.trim())
    .filter(Boolean);
}

/** Only the values that differ from the saved item. Empty when nothing changed. */
export function changes(item, values) {
  return Object.fromEntries(
    Object.entries(values).filter(([name, value]) => JSON.stringify(value) !== JSON.stringify(item[name])),
  );
}

/** The list with this item replaced, or added at the end when it is new. */
export function withItem(items, saved) {
  return items.some((item) => item.id === saved.id)
    ? items.map((item) => (item.id === saved.id ? saved : item))
    : [...items, saved];
}
