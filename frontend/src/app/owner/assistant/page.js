import { redirect } from "next/navigation";

/** The assistant is on Home now. Old links still work. */
export default function AssistantPage() {
  redirect("/owner");
}
