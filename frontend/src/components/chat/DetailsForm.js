import Card from "@/components/chat/Card";
import Field from "@/components/ui/Field";

export const DETAILS_FORM = "details";

/** Name, phone and address. The button that sends it is outside, with form={DETAILS_FORM}. */
export default function DetailsForm({ draft, areas, errors, onSave }) {
  const { customer, booking } = draft;

  function submit(event) {
    event.preventDefault();
    const { problem = "", ...details } = Object.fromEntries(
      [...new FormData(event.currentTarget)].map(([name, value]) => [name, value.trim()]),
    );
    onSave(details, problem);
  }

  return (
    <Card label="Aap ki details">
      <form id={DETAILS_FORM} onSubmit={submit} className="flex flex-col gap-3.5">
        <div className="grid grid-cols-2 gap-3">
          <Text label="Naam" name="name" autoComplete="name" value={customer.name} error={errors.name} />
          <Text label="Phone" name="phone" type="tel" autoComplete="tel" value={customer.phone} error={errors.phone} />
        </div>
        <Field as="select" label="Area" name="area" required defaultValue={customer.area ?? ""} error={errors.area}>
          <option value="" disabled>
            Area chunein
          </option>
          {areas.map((area) => (
            <option key={area}>{area}</option>
          ))}
        </Field>
        <Text
          label="Ghar ka pata"
          name="address"
          autoComplete="street-address"
          placeholder="House, street, phase"
          value={customer.address}
          error={errors.address}
        />
        {booking && (
          <Field
            label={booking.skill === "ac" ? "AC ya masla" : "Masla"}
            name="problem"
            maxLength={200}
            placeholder={booking.skill === "ac" ? "Gree, 1.5 ton" : "Kya kharab hai?"}
            defaultValue={booking.problem}
            error={errors.problem}
          />
        )}
      </form>
    </Card>
  );
}

function Text({ value, ...props }) {
  return <Field required maxLength={200} defaultValue={value ?? ""} {...props} />;
}
