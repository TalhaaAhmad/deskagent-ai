import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";

/**
 * A page of the dashboard: its list, and what is open beside it. On a smaller screen the open part takes the place of
 * the list, with a way back. panel is null when nothing is open.
 */
export default function Split({ head, panel, back, onBack, children }) {
  const list = panel ? "max-lg:hidden" : "";
  return (
    <div className="px-5 pt-[26px] pb-10 md:px-10 md:pt-10 md:pb-12 xl:px-14">
      <div className={list}>{head}</div>
      <div className="flex items-start gap-8">
        <div className={`min-w-0 flex-1 ${list}`}>{children}</div>
        {panel && (
          <div className="min-w-0 max-lg:mx-auto max-lg:w-full max-lg:max-w-[560px] lg:sticky lg:top-10 lg:w-[342px] lg:flex-none">
            <Button look="text" onClick={onBack} className="mb-2 -ml-3 lg:hidden">
              <Icon name="back" size={19} />
              {back}
            </Button>
            {panel}
          </div>
        )}
      </div>
    </div>
  );
}
