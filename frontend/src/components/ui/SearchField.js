import Icon from "@/components/ui/Icon";

/** label is read aloud. onChange gets the text. */
export default function SearchField({ label, placeholder, value, onChange }) {
  return (
    <div className="relative min-w-[200px] flex-[0_1_320px]">
      <span className="absolute top-[13px] left-3.5 text-grey">
        <Icon name="search" size={20} />
      </span>
      <input
        type="search"
        aria-label={label}
        placeholder={placeholder}
        maxLength={100}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-[46px] w-full rounded-xl border-[1.5px] border-field bg-white pr-3.5 pl-[42px]"
      />
    </div>
  );
}
