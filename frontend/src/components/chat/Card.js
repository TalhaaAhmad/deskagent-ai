/** The white card under the messages that holds a step. */
export default function Card({ label, className = "", children }) {
  return (
    <section aria-label={label} className={`rounded-[20px] bg-white p-[18px] shadow-card ${className}`}>
      {children}
    </section>
  );
}
