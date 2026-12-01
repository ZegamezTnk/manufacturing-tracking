import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";

import { Providers } from "@/components/providers";
import { Sidebar } from "@/components/sidebar";

import "./globals.css";

const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });
const mono = JetBrains_Mono({ variable: "--font-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Manufacturing Tracking",
  description: "Track Orders through manufacturing Steps and the Resources they consume.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className={`${inter.variable} ${mono.variable} font-sans text-sm`}>
        <Providers>
          <div className="flex min-h-screen flex-wrap">
            <Sidebar />
            <main className="flex min-w-0 flex-[999_1_560px] flex-col gap-6 px-8 pb-10 pt-7">
              {children}
            </main>
          </div>
        </Providers>
      </body>
    </html>
  );
}
