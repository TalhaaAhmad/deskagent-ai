import { Anek_Latin } from "next/font/google";
import "./globals.css";

const anek = Anek_Latin({ subsets: ["latin"], variable: "--font-anek" });

export const metadata = {
  title: "DeskAgent",
  description: "Book AC and home services, or order parts.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={anek.variable}>
      <body className="font-sans">{children}</body>
    </html>
  );
}
