"use client";

import { useState } from "react";
import Button from "@/components/ui/Button";
import Drawing from "@/components/ui/Drawing";
import Field from "@/components/ui/Field";
import Logo from "@/components/ui/Logo";
import { auth } from "@/lib/api";
import { BUSINESS } from "@/lib/brand";

const FIRST_PAGE = "/owner";
const THINGS = [
  { skill: "ac", name: "AC service" },
  { name: "Remote" },
  { skill: "geyser", name: "Geyser" },
  { skill: "plumbing", name: "Tap" },
  { skill: "ac", name: "Gas refill" },
  { skill: "electrical", name: "Wiring" },
  { name: "Filter" },
];

/** Where the visitor wanted to go. Only our own dashboard, never another website. */
function nextPage() {
  const next = new URLSearchParams(window.location.search).get("next") ?? "";
  return /^\/owner(\/|\?|$)/.test(next) ? next : FIRST_PAGE;
}

export default function LoginPage() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function signIn(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const { email, password } = Object.fromEntries(new FormData(form));
    setBusy(true);
    setError(null);
    try {
      await auth.login(email, password);
      window.location.assign(nextPage());
    } catch (problem) {
      setError(problem.message);
      setBusy(false);
      form.elements.password.value = "";
      form.elements.password.focus();
    }
  }

  return (
    <div className="flex min-h-dvh flex-col">
      <main className="grid flex-1 place-items-center px-5 py-12">
        {/* post, so a password never reaches the address bar, even before the page has fully loaded */}
        <form method="post" onSubmit={signIn} className="w-full max-w-[360px]">
          <Logo size={44} />
          <h1 className="pt-6 pb-7 text-[32px] leading-[1.15] font-medium tracking-[-0.035em]">Sign in to {BUSINESS}</h1>
          <div className="flex flex-col gap-4">
            <Field label="Email" name="email" type="email" autoComplete="username" maxLength={200} required />
            <Field label="Password" name="password" type="password" autoComplete="current-password" maxLength={200} required />
            {error && (
              <p role="alert" className="text-danger">
                {error}
              </p>
            )}
            <Button look="fill" type="submit" disabled={busy} className="mt-1.5 min-h-[50px] w-full">
              {busy ? "Signing in" : "Sign in"}
            </Button>
          </div>
        </form>
      </main>
      <div className="flex flex-wrap justify-center gap-x-6 gap-y-4 px-5 pb-10 opacity-55 sm:gap-x-11 sm:pb-12">
        {THINGS.map((thing) => (
          <Drawing key={thing.name} {...thing} />
        ))}
      </div>
    </div>
  );
}
