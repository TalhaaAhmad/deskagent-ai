import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";

/** What a button did. onUndo takes it back. */
export default function Done({ busy, onUndo, children }) {
  return (
    <div role="status" className="flex min-h-10 flex-1 items-center gap-2.5">
      <Icon name="check" size={19} className="text-good" />
      <span className="min-w-0 flex-1">{children}</span>
      {onUndo && (
        <Button look="text" disabled={busy} onClick={onUndo}>
          Undo
        </Button>
      )}
    </div>
  );
}
