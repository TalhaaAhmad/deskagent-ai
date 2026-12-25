"use client";

import { useEffect, useState } from "react";
import Button from "@/components/ui/Button";
import { auth, goToSignIn } from "@/lib/api";

/** Shows the dashboard to someone who is signed in, and sends everyone else to /login. The server checks too. */
export default function SignedInOnly({ children }) {
  const [signedIn, setSignedIn] = useState(false);
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    auth
      .me()
      .then(() => current && setSignedIn(true))
      .catch((problem) => {
        if (!current) return;
        if (problem.code === "not_signed_in") goToSignIn();
        else setError(problem.message);
      });
    return () => {
      current = false;
    };
  }, [attempt]);

  if (signedIn) return children;
  if (!error) return <p className="p-7 text-grey">Opening the dashboard</p>;
  return (
    <div role="alert" className="flex flex-wrap items-center gap-4 p-7">
      <p className="text-danger">{error}</p>
      <Button
        onClick={() => {
          setError(null);
          setAttempt(attempt + 1);
        }}
      >
        Try again
      </Button>
    </div>
  );
}
