// What the business is called, and its phone number. Change them here, or on Vercel, and nowhere else.

export const BUSINESS = process.env.NEXT_PUBLIC_BUSINESS_NAME || "Aangan";

/** Such as 03001234567. Without it, no button offers to call the team. */
export const TEAM_PHONE = process.env.NEXT_PUBLIC_TEAM_PHONE || null;
