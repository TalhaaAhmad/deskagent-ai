import Drawing from "@/components/ui/Drawing";

/** The drawing of a kind of work or a product, as older pages ask for it. New pages use Drawing itself. */
export default function KindBadge({ kind, name, className = "" }) {
  return <Drawing skill={kind} name={name} size={44} className={className} />;
}
