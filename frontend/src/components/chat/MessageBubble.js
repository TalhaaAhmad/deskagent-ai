/** One message. The customer's are on the right. The words are always plain text. */
export default function MessageBubble({ sender, children }) {
  const mine = sender === "customer";
  return (
    <div className={`flex flex-col ${mine ? "items-end" : "items-start"}`}>
      {sender === "person" && <span className="pb-1 text-sm text-grey">Hamari team</span>}
      <p
        className={`max-w-[84%] rounded-[18px] px-[15px] py-[11px] break-words whitespace-pre-line ${
          mine ? "rounded-br-[5px] bg-brand text-white" : "rounded-bl-[5px] bg-white shadow-bubble"
        }`}
      >
        {children}
      </p>
    </div>
  );
}
