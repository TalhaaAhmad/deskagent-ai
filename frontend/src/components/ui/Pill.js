/** A short question or answer to tap, in a round outline. */
export default function Pill({ className = "", ...props }) {
  return (
    <button
      type="button"
      className={`inline-flex min-h-11 flex-none items-center rounded-full border border-edge bg-white px-4 whitespace-nowrap text-text disabled:opacity-60 ${className}`}
      {...props}
    />
  );
}
