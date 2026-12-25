import Icon from "@/components/ui/Icon";

/** label is read aloud. onChange gets the text. */
export default function SearchField({ label, placeholder, value, onChange }) {
  return (
    <div className="relative w-full sm:w-[300px]">
      <Icon name="search" size={18} className="absolute top-[13px] left-[13px] text-grey" />
      <input
        type="search"
        aria-label={label}
        placeholder={placeholder}
        maxLength={100}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-11 w-full rounded-[10px] border border-field bg-white pr-[13px] pl-10 text-base md:text-[length:inherit]"
      />
    </div>
  );
}
