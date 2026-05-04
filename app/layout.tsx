import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Funding Fee Dashboard",
  description: "Realtime funding fee heatmap for USDT perpetual futures"
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
