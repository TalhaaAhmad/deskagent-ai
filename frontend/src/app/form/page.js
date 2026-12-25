"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import Card from "@/components/chat/Card";
import ChatHeader from "@/components/chat/ChatHeader";
import Confirmed from "@/components/chat/Confirmed";
import Summary from "@/components/chat/Summary";
import TimePicker from "@/components/chat/TimePicker";
import Button from "@/components/ui/Button";
import Field from "@/components/ui/Field";
import Icon from "@/components/ui/Icon";
import { customer } from "@/lib/api";
import { forgetChat, savedChat, saveChat } from "@/lib/chat";
import { moveDate, rupees } from "@/lib/format";

const FORM = "booking";
const MOST = 50;

/** A completely new page and not the router, which would show the chat as it was before the booking. */
// eslint-disable-next-line @next/next/no-location-assign-relative-destination
const openChat = () => window.location.assign("/");

/** ?chat=off says that the chat isn't working now. */
export default function FormPage() {
  return (
    <Suspense>
      <BookingForm />
    </Suspense>
  );
}

/**
 * The booking goes into the chat this browser already has, so the customer finds it there later.
 * A chat that is gone, or that a person is answering, can't take it. Then it gets a chat of its own.
 */
async function sendForm(body) {
  const saved = savedChat();
  if (saved) {
    try {
      return { chat: saved, draft: await customer.createDraft(saved, body) };
    } catch (problem) {
      if (!["not_found", "not_allowed_now"].includes(problem.code)) throw problem;
      if (problem.code === "not_found") forgetChat();
    }
  }
  const { id, token } = await customer.startChat("form");
  const draft = await customer.createDraft({ id, token }, body);
  if (!savedChat()) saveChat({ id, token });
  return { chat: { id, token }, draft };
}

function BookingForm() {
  const chatIsOff = useSearchParams().get("chat") === "off";
  const [catalogue, setCatalogue] = useState(null);
  const [serviceId, setServiceId] = useState("");
  const [productId, setProductId] = useState("");
  const [quantity, setQuantity] = useState(1);
  const [area, setArea] = useState("");
  const [times, setTimes] = useState(null); // { for, days }. for is the service and area they belong to
  const [from, setFrom] = useState(null); // look for free days from this date on
  const [picked, setPicked] = useState({}); // { date, startAt }
  const [sent, setSent] = useState(null); // { chat, draft }, to check before confirming
  const [request, setRequest] = useState(null); // confirmed
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null); // { message, fields }
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let current = true;
    customer
      .catalogue()
      .then((found) => current && setCatalogue(found))
      .catch((problem) => current && setError(problem));
    return () => {
      current = false;
    };
  }, [reload]);

  useEffect(() => {
    if (error) document.querySelector(`#${FORM} [aria-invalid]`)?.focus();
  }, [error]);

  const wanted = serviceId && area ? `${serviceId} ${area} ${from ?? ""}` : null;
  useEffect(() => {
    if (!wanted) return;
    let current = true;
    customer
      .slots(serviceId, area, from)
      .then(({ days }) => current && setTimes({ for: wanted, days }))
      .catch((problem) => current && setError(problem));
    return () => {
      current = false;
    };
  }, [wanted, serviceId, area, from, reload]);

  const days = times?.for === wanted ? times.days : null;
  const service = catalogue?.services.find((option) => String(option.id) === serviceId);
  const date = picked.date ?? days?.find((option) => option.slots.length)?.date;
  const startAt = days?.flatMap((option) => option.slots).find((slot) => slot.start_at === picked.startAt)?.start_at;

  /** The chosen time may not be free for another service or area. */
  function choose(set) {
    return (event) => {
      set(event.target.value);
      setPicked({});
      setFrom(null);
    };
  }

  function lookAgain() {
    setPicked({});
    setReload((n) => n + 1);
  }

  async function run(work) {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (problem) {
      setError(problem);
      if (problem.code === "slot_taken") {
        setSent(null); // back to the form, with everything else still filled in
        lookAgain();
      } else if (problem.data?.draft && sent) {
        setSent({ ...sent, draft: problem.data.draft }); // for example a new price
      } else if (problem.code === "out_of_stock") {
        setSent(null);
      }
    }
    setBusy(false);
  }

  function check(event) {
    event.preventDefault();
    send(new FormData(event.currentTarget), productId ? quantity : 0);
  }

  function send(data, count) {
    const value = (name) => data.get(name)?.trim() ?? "";
    if (service && !startAt) return setError({ message: "Pehle waqt chunein.", fields: {} });
    if (!service && !count) return setError({ message: "Kaam ya part chunein.", fields: {} });
    const body = {
      customer: { name: value("name"), phone: value("phone"), area, address: value("address") },
      booking: service ? { service_id: service.id, start_at: startAt, problem: value("problem") } : null,
      order_items: count ? [{ product_id: Number(productId), quantity: count }] : [],
    };
    run(async () => {
      setSent(await sendForm(body));
      window.scrollTo(0, 0);
    });
  }

  /** The + and - of the summary. The server works out the new total. */
  function changeQuantity(_, count) {
    if (count) setQuantity(count);
    else setProductId("");
    send(new FormData(document.getElementById(FORM)), count);
  }

  const confirm = () =>
    run(async () => {
      const done = await customer.confirmDraft(sent.chat, sent.draft.id, sent.draft.version);
      setRequest(done.request);
      window.scrollTo(0, 0);
    });

  /** The Team button: the same as in the chat, and then the chat itself, where the team answers. */
  const askTeam = () =>
    run(async () => {
      const chat = savedChat() ?? (await customer.startChat("form"));
      await customer.askForPerson(chat);
      if (!savedChat()) saveChat(chat);
      openChat();
    });

  // The message is in the customer's language. The fields only say where the mistake is.
  const errors = Object.fromEntries(Object.keys(error?.fields ?? {}).map((field) => [field, error.message]));
  const step = request ? "done" : sent ? "summary" : "form";
  const alert = error && (
    <div role="alert" className="flex flex-wrap items-center gap-3">
      <p className="text-danger">{error.message}</p>
      {(!catalogue || (wanted && !days)) && (
        <Button
          onClick={() => {
            setError(null);
            lookAgain();
          }}
        >
          Dobara koshish karein
        </Button>
      )}
    </div>
  );

  return (
    <div className="mx-auto flex min-h-dvh max-w-[600px] flex-col bg-page">
      <ChatHeader
        note="Booking form"
        busy={busy}
        onBack={() => (step === "summary" ? setSent(null) : openChat())}
        onPerson={askTeam}
      />
      <main className="flex flex-1 flex-col gap-4 px-4 py-4">
        {step === "form" && chatIsOff && (
          <p className="rounded-[18px] bg-electrical px-4 py-3.5 text-electrical-ink">
            Chat abhi band hai. Yahan se booking ho jayegi.
          </p>
        )}
        {!catalogue && !error && <p className="text-grey">Khul raha hai</p>}
        {!catalogue && alert}

        {catalogue && (
          // Hidden and not removed, so nothing that was typed is lost.
          <form id={FORM} hidden={step !== "form"} onSubmit={check}>
            <div className="flex flex-col gap-4">
              <Card label="Kaam">
                <div className="flex flex-col gap-3.5">
                  <Field as="select" label="Kya kaam hai?" value={serviceId} onChange={choose(setServiceId)} error={errors.service_id}>
                    <option value="">Sirf part chahiye</option>
                    {catalogue.services.map((option) => (
                      <option key={option.id} value={option.id}>
                        {option.name}, {rupees(option.price)}
                      </option>
                    ))}
                  </Field>
                  {service && (
                    <Field
                      label={service.skill === "ac" ? "AC ya masla" : "Masla"}
                      name="problem"
                      maxLength={200}
                      placeholder={service.skill === "ac" ? "Gree, 1.5 ton" : "Kya kharab hai?"}
                      error={errors.problem}
                    />
                  )}
                  <div className="grid grid-cols-[1fr_96px] gap-3">
                    <Field
                      as="select"
                      label="Koi part chahiye?"
                      value={productId}
                      onChange={(event) => setProductId(event.target.value)}
                      error={errors.order_items}
                    >
                      <option value="">Nahi</option>
                      {catalogue.products
                        .filter((option) => option.in_stock)
                        .map((option) => (
                          <option key={option.id} value={option.id}>
                            {option.size ? `${option.name}, ${option.size}` : option.name}, {rupees(option.price)}
                          </option>
                        ))}
                    </Field>
                    <Field
                      label="Kitne"
                      type="number"
                      inputMode="numeric"
                      min={1}
                      max={MOST}
                      required={Boolean(productId)}
                      disabled={!productId}
                      value={quantity || ""}
                      onChange={(event) => setQuantity(Number(event.target.value))}
                      error={errors.quantity}
                    />
                  </div>
                </div>
              </Card>

              <Card label="Aap ki details">
                <div className="flex flex-col gap-3.5">
                  <div className="grid grid-cols-2 gap-3">
                    <Field label="Naam" name="name" autoComplete="name" required maxLength={200} error={errors.name} />
                    <Field label="Phone" name="phone" type="tel" autoComplete="tel" required maxLength={200} error={errors.phone} />
                  </div>
                  <Field as="select" label="Area" required value={area} onChange={choose(setArea)} error={errors.area}>
                    <option value="" disabled>
                      Area chunein
                    </option>
                    {catalogue.areas.map((name) => (
                      <option key={name}>{name}</option>
                    ))}
                  </Field>
                  <Field
                    label="Ghar ka pata"
                    name="address"
                    autoComplete="street-address"
                    placeholder="House, street, phase"
                    required
                    maxLength={200}
                    error={errors.address}
                  />
                </div>
              </Card>

              {service && !area && <p className="px-1 text-grey">Area chunein, phir khali waqt nazar aayenge.</p>}
              {wanted && !days && !error && <p className="px-1 text-grey">Khali waqt dekh rahe hain</p>}
              {days?.length === 0 && <p className="px-1 text-grey">In dinon mein koi waqt khali nahi. Team se baat karein.</p>}
              {days?.length > 0 && (
                <>
                  <TimePicker
                    days={days}
                    date={date}
                    startAt={startAt}
                    busy={busy}
                    onDate={(chosen) => setPicked({ date: chosen })}
                    onTime={(chosen) => setPicked({ date, startAt: chosen })}
                  />
                  <div className="flex justify-between gap-3">
                    {from && (
                      <TextButton
                        onClick={() => {
                          setPicked({});
                          setFrom(null);
                        }}
                      >
                        Pehle ke din
                      </TextButton>
                    )}
                    <TextButton
                      className="ml-auto"
                      onClick={() => {
                        setPicked({});
                        setFrom(moveDate(days.at(-1).date, 1));
                      }}
                    >
                      Baad ke din
                    </TextButton>
                  </div>
                </>
              )}
              {alert}
            </div>
          </form>
        )}

        {step === "summary" && (
          <>
            <Summary draft={sent.draft} busy={busy} onChangeTime={() => setSent(null)} onQuantity={changeQuantity} />
            {alert}
          </>
        )}
        {step === "done" && (
          <>
            <Confirmed request={request} />
            <TextButton className="self-center" onClick={openChat}>
              Chat par jayein
            </TextButton>
          </>
        )}
      </main>

      {catalogue && step !== "done" && (
        <footer className="sticky bottom-0 border-t border-line bg-white px-4 pt-3 pb-5">
          {step === "form" ? (
            <Button look="fill" type="submit" form={FORM} disabled={busy} className="min-h-[52px] w-full">
              Request check karein
            </Button>
          ) : (
            <Button look="fill" disabled={busy} onClick={confirm} className="min-h-[54px] w-full">
              <Icon name="check" />
              Confirm, {rupees(sent.draft.total)}
            </Button>
          )}
        </footer>
      )}
    </div>
  );
}

function TextButton({ className = "", ...props }) {
  return <button type="button" className={`min-h-11 px-1 font-semibold text-brand ${className}`} {...props} />;
}
