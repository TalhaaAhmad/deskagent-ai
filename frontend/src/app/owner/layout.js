import AssistantProvider from "@/components/owner/Assistant";
import OwnerNav from "@/components/owner/OwnerNav";
import SignedInOnly from "@/components/owner/SignedInOnly";

// The bar at the bottom of a phone covers the page, so the page leaves room for it.
export default function OwnerLayout({ children }) {
  return (
    <SignedInOnly>
      <div className="flex min-h-dvh text-base md:text-[15px]">
        <OwnerNav />
        <AssistantProvider>
          <main className="min-w-0 flex-1 pb-20 md:pb-0">{children}</main>
        </AssistantProvider>
      </div>
    </SignedInOnly>
  );
}
