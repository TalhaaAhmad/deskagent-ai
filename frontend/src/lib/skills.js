/** The skills of docs/API.md, as the owner reads them. */
export const SKILLS = { ac: "AC", geyser: "Geyser", plumbing: "Plumbing", electrical: "Electrical" };

/** ["ac", "geyser"] -> "AC, geyser" */
export function skillWords(skills) {
  const names = skills.map((skill) => SKILLS[skill] ?? skill);
  return names.map((name, i) => (i && name !== "AC" ? name.toLowerCase() : name)).join(", ");
}
