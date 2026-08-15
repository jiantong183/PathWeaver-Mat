import type { NextConfig } from "next";

const staticExport = process.env.PATHWEAVER_STATIC_EXPORT === "1";
const configuredBasePath = (process.env.PATHWEAVER_BASE_PATH ?? "")
  .trim()
  .replace(/\/$/, "");
const basePath = configuredBasePath
  ? configuredBasePath.startsWith("/")
    ? configuredBasePath
    : `/${configuredBasePath}`
  : "";

const nextConfig: NextConfig = staticExport
  ? {
      output: "export",
      // The viewer has one route and no route navigation. Vinext 1.0.0-beta.2
      // skips the root HTML when output:export and basePath are combined, so
      // GitHub project Pages uses an asset prefix while keeping index.html at
      // the artifact root.
      assetPrefix: basePath,
      trailingSlash: false,
    }
  : {};

export default nextConfig;
