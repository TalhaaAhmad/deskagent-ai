import { ButtonLink } from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { TEAM_PHONE } from "@/lib/brand";

/** What to do first when something is dangerous. The words are fixed, so they never wait for the AI. */
export function Danger() {
  return (
    <section
      aria-label="Zaroori"
      className="animate-in rounded-2xl border border-danger-edge bg-danger-soft p-[18px] sm:p-[22px]"
    >
      <h2 className="flex items-center gap-2.5 font-medium text-danger">
        <Icon name="warning" />
        Pehle ye karein
      </h2>
      <ol className="flex list-decimal flex-col gap-2.5 pt-3.5 pb-3 pl-[22px]">
        <li>Dhuan ya aag ho to foran bahar niklein aur 1122 par call karein.</li>
        <li>Machine ko haath na lagayein. Mumkin ho to uska breaker ya main switch gira dein.</li>
        <li>Technician ke dekhne tak dobara na chalayein.</li>
      </ol>
      <p lang="en" className="pb-5 text-[15px] text-grey">
        Smoke or fire: leave now and call 1122. Otherwise don’t touch the unit, switch off its breaker if that is safe, and
        don’t use it again.
      </p>
      <div className="flex flex-wrap gap-2">
        <ButtonLink href="tel:1122" look="fill" className="flex-1 bg-danger">
          <Icon name="phone" size={18} />
          1122
        </ButtonLink>
        <CallTeam className="flex-1 border-danger-edge" />
      </div>
    </section>
  );
}

/** Only when the business gave its number. See lib/brand.js. */
export function CallTeam({ className = "", children = "Team ko call karein" }) {
  if (!TEAM_PHONE) return null;
  return (
    <ButtonLink href={`tel:${TEAM_PHONE}`} className={className}>
      <Icon name="phone" size={18} />
      {children}
    </ButtonLink>
  );
}

/** While a person has the chat. */
export function WithTeam() {
  return (
    <div className="flex animate-in flex-wrap items-center gap-3 rounded-[14px] border border-line px-4 py-3.5">
      <span className="flex-[1_1_200px]">Jawab isi chat mein aayega.</span>
      <CallTeam>Call karein</CallTeam>
    </div>
  );
}
