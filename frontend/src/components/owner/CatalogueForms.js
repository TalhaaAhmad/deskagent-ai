import EditForm, { Together } from "@/components/owner/EditForm";
import Check, { CheckGroup } from "@/components/ui/Check";
import Field from "@/components/ui/Field";
import KindBadge from "@/components/ui/KindBadge";
import { owner } from "@/lib/api";
import { changes, words } from "@/lib/forms";
import { SKILLS } from "@/lib/skills";

const WORDS_HINT = "Separate with commas. The AI uses these to understand customers.";

/** Saves only what changed. onSaved gets the item as the server keeps it. */
async function save(item, values, add, edit) {
  if (!item) return add(values);
  const changed = changes(item, values);
  return Object.keys(changed).length ? edit(item.id, changed) : item;
}

function NameFields({ item, errors }) {
  return (
    <>
      <Field label="Name" name="name" required maxLength={80} defaultValue={item?.name} error={errors.name} />
      <Field
        label="Words customers use"
        name="other_names"
        maxLength={600}
        defaultValue={item?.other_names.join(", ")}
        hint={WORDS_HINT}
        error={errors.other_names}
      />
    </>
  );
}

function NumberField(props) {
  return <Field type="number" inputMode="numeric" min={0} step={1} required {...props} />;
}

/** service is null for a new one. */
export function ServiceForm({ service, onSaved, onClose }) {
  async function submit(data) {
    const values = {
      name: data.get("name").trim(),
      other_names: words(data.get("other_names")),
      skill: data.get("skill"),
      duration_min: Number(data.get("duration_min")),
      price: Number(data.get("price")),
      visit_fee: Number(data.get("visit_fee")),
      active: data.has("active"),
    };
    onSaved(await save(service, values, owner.addService, owner.editService));
  }

  return (
    <EditForm
      back="Catalogue"
      title={service?.name ?? "New service"}
      badge={<KindBadge kind={service?.skill ?? "ac"} className="size-[52px]" />}
      onSave={submit}
      onClose={onClose}
    >
      {({ errors }) => (
        <>
          <NameFields item={service} errors={errors} />
          <Together>
            <NumberField label="Price, Rs" name="price" defaultValue={service?.price} error={errors.price} />
            <NumberField label="Visit fee, Rs" name="visit_fee" defaultValue={service?.visit_fee ?? 500} error={errors.visit_fee} />
          </Together>
          <Together>
            <Field as="select" label="Skill needed" name="skill" defaultValue={service?.skill} error={errors.skill}>
              {Object.entries(SKILLS).map(([skill, name]) => (
                <option key={skill} value={skill}>
                  {name}
                </option>
              ))}
            </Field>
            <NumberField
              label="Minutes"
              name="duration_min"
              min={30}
              max={480}
              step={30}
              defaultValue={service?.duration_min ?? 90}
              error={errors.duration_min}
            />
          </Together>
          <CheckGroup label="Availability" error={errors.active}>
            <Check name="active" defaultChecked={service?.active ?? true}>
              Customers can book this
            </Check>
          </CheckGroup>
        </>
      )}
    </EditForm>
  );
}

/** product is null for a new one. */
export function ProductForm({ product, onSaved, onClose }) {
  async function submit(data) {
    const values = {
      name: data.get("name").trim(),
      other_names: words(data.get("other_names")),
      size: data.get("size").trim() || null,
      price: Number(data.get("price")),
      stock: Number(data.get("stock")),
      active: data.has("active"),
    };
    onSaved(await save(product, values, owner.addProduct, owner.editProduct));
  }

  return (
    <EditForm
      back="Catalogue"
      title={product?.name ?? "New product"}
      badge={<KindBadge name={product?.name} className="size-[52px]" />}
      onSave={submit}
      onClose={onClose}
    >
      {({ errors }) => (
        <>
          <NameFields item={product} errors={errors} />
          <Together>
            <NumberField label="Price, Rs" name="price" defaultValue={product?.price} error={errors.price} />
            <NumberField label="In stock" name="stock" defaultValue={product?.stock} error={errors.stock} />
            <Field label="Size, if any" name="size" maxLength={40} defaultValue={product?.size ?? ""} error={errors.size} />
          </Together>
          <CheckGroup label="Availability" error={errors.active}>
            <Check name="active" defaultChecked={product?.active ?? true}>
              Customers can order this
            </Check>
          </CheckGroup>
        </>
      )}
    </EditForm>
  );
}
