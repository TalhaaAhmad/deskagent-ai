import { Geist } from "next/font/google";
import { BUSINESS } from "@/lib/brand";
import "./globals.css";

const geist = Geist({ subsets: ["latin"], variable: "--font-geist" });

export const metadata = {
  title: BUSINESS,
  description: "Book AC and home services, or order parts.",
};

// cover: the page may go under the round corners of a phone. The bars at the bottom leave room.
export const viewport = { width: "device-width", initialScale: 1, viewportFit: "cover", themeColor: "#ffffff" };

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={geist.variable}>
      <body className="font-sans">{children}</body>
    </html>
  );
}
