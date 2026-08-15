import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PathWeaver-Mat 证据链工作台",
  description: "面向固态电解质离子迁移研究的文献证据、PDF 定位与 Research Gap 核验界面。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
