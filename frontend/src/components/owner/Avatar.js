const COLOURS = [
  "bg-geyser text-geyser-ink",
  "bg-electrical text-electrical-ink",
  "bg-part text-part-ink",
  "bg-ac text-ac-ink",
  "bg-plumbing text-plumbing-ink",
];

/** The colours that belong to this id, wherever the person is shown. */
export const colours = (id) => COLOURS[id % COLOURS.length];

/** The first letter of a name in a coloured circle. The same id always gets the same colour. */
export default function Avatar({ id, name, className = "size-11" }) {
  return (
    <span
      aria-hidden="true"
      className={`grid flex-none place-items-center rounded-full font-bold ${colours(id)} ${className}`}
    >
      {name.trim()[0]?.toUpperCase()}
    </span>
  );
}
