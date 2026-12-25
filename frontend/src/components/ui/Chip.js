import Dot from "@/components/ui/Dot";

const TONES = { warn: "warn", part: "warn", good: "good", off: "idle" };

/** As older pages ask for it. New pages use Dot itself. */
export default function Chip({ tone, children }) {
  return <Dot tone={TONES[tone]}>{children}</Dot>;
}
