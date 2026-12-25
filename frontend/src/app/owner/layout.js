import OwnerNav from "@/components/owner/OwnerNav";
import SignedInOnly from "@/components/owner/SignedInOnly";

// The menu is beside the page on a laptop and above it on a phone.
export default function OwnerLayout({ children }) {
  return (
    <SignedInOnly>
      <div className="flex min-h-dvh flex-wrap content-start sm:content-stretch">
        <OwnerNav />
        <main className="min-w-0 flex-[999_1_560px]">{children}</main>
      </div>
    </SignedInOnly>
  );
}
