"use client";

import { useState } from "react";
import Button from "@/components/ui/Button";
import Field from "@/components/ui/Field";
import Icon from "@/components/ui/Icon";
import TechnicianPicture from "@/components/ui/TechnicianPicture";
import { auth } from "@/lib/api";

const FIRST_PAGE = "/owner";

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
    <div className="flex min-h-dvh flex-wrap bg-white text-[17px]">
      <div className="flex flex-[1_1_420px] flex-col justify-center gap-[30px] bg-soft px-[clamp(24px,5vw,80px)] py-12 text-brand">
        <p className="flex items-center gap-3 text-2xl font-extrabold">
          <span className="grid size-[46px] place-items-center rounded-[15px] bg-brand text-white">
            <Icon name="chat" size={24} />
          </span>
          DeskAgent
        </p>
        <TechnicianPicture />
        <p className="max-w-[460px] text-[26px] leading-tight font-bold">Every booking, order and chat in one place.</p>
      </div>
      <main className="grid flex-[1_1_420px] place-items-center px-6 py-12">
        {/* post, so a password never reaches the address bar, even before the page has fully loaded */}
        <form method="post" onSubmit={signIn} className="flex w-full max-w-[380px] flex-col gap-5">
          <h1 className="text-[34px] leading-tight font-extrabold">Welcome back</h1>
          <Field label="Email" name="email" type="email" autoComplete="username" maxLength={200} required />
          <Field
            label="Password"
            name="password"
            type="password"
            autoComplete="current-password"
            maxLength={200}
            required
          />
          {error && (
            <p role="alert" className="text-danger">
              {error}
            </p>
          )}
          <Button look="fill" type="submit" disabled={busy} className="min-h-[54px] w-full">
            {busy ? "Signing in" : "Sign in"}
          </Button>
        </form>
      </main>
    </div>
  );
}
