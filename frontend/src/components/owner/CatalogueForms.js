import EditForm, { Together } from "@/components/owner/EditForm";
import { Check, Choices } from "@/components/ui/Choice";
import Drawing from "@/components/ui/Drawing";
import Field from "@/components/ui/Field";
import { owner } from "@/lib/api";
import { changes, words } from "@/lib/forms";
import { SKILLS } from "@/lib/skills";

const WORDS_HINT = "The AI matches these too. Separate them with commas.";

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
      title={service?.name ?? "New service"}
      picture={<Drawing skill={service?.skill ?? "ac"} name={service?.name} size={52} />}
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
          <Choices label="Availability" error={errors.active}>
            <Check name="active" defaultChecked={service?.active ?? true}>
              Customers can book this
            </Check>
          </Choices>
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
      title={product?.name ?? "New product"}
      picture={<Drawing name={product?.name} size={52} />}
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
          <Choices label="Availability" error={errors.active}>
            <Check name="active" defaultChecked={product?.active ?? true}>
              Customers can order this
            </Check>
          </Choices>
        </>
      )}
    </EditForm>
  );
}

/** answer is null for a new one. */
export function AnswerForm({ answer, onSaved, onClose }) {
  async function submit(data) {
    const values = {
      question: data.get("question").trim(),
      answer: data.get("answer").trim(),
      active: data.has("active"),
    };
    onSaved(await save(answer, values, owner.addFaq, owner.editFaq));
  }

  return (
    <EditForm
      title={answer?.question ?? "New answer"}
      onSave={submit}
      onClose={onClose}
    >
      {({ errors }) => (
        <>
          <Field
            label="Customer asks"
            name="question"
            required
            maxLength={200}
            defaultValue={answer?.question}
            error={errors.question}
          />
          <Field
            as="textarea"
            label="The AI answers"
            name="answer"
            rows={4}
            required
            maxLength={1000}
            defaultValue={answer?.answer}
            hint="Write it in English. The AI answers in the customer's language."
            error={errors.answer}
          />
          <Choices label="Status" error={errors.active}>
            <Check name="active" defaultChecked={answer?.active ?? true}>
              The AI can use this
            </Check>
          </Choices>
        </>
      )}
    </EditForm>
  );
}
