import type { Metadata } from "next";
import "./styles.css";

export const metadata: Metadata = {
  title: "Trade Reconciliation",
  description: "Exception management dashboard for trade reconciliation"
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
