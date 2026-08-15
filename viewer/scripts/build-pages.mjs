import { spawn } from "node:child_process";
import { access, readFile, rename, rm, writeFile } from "node:fs/promises";
import { once } from "node:events";
import { fileURLToPath } from "node:url";
import path from "node:path";

const viewerRoot = fileURLToPath(new URL("../", import.meta.url));
const vinextCli = fileURLToPath(
  new URL("../node_modules/vinext/dist/cli.js", import.meta.url),
);

const repositoryName = process.env.GITHUB_REPOSITORY?.split("/").at(-1) ?? "";
const inferredBasePath =
  process.env.GITHUB_ACTIONS === "true" &&
  repositoryName &&
  !repositoryName.endsWith(".github.io")
    ? `/${repositoryName}`
    : "";

const env = {
  ...process.env,
  PATHWEAVER_STATIC_EXPORT: "1",
  PATHWEAVER_BASE_PATH:
    process.env.PATHWEAVER_BASE_PATH ?? inferredBasePath,
};
const exportRoot = path.join(viewerRoot, "dist", "client");

// Avoid accepting stale output if a new static build fails before writing.
await rm(path.join(viewerRoot, "dist"), { recursive: true, force: true });

const child = spawn(process.execPath, [vinextCli, "build"], {
  cwd: viewerRoot,
  env,
  stdio: "inherit",
});

const [code, signal] = await once(child, "exit");

// Vinext writes assetPrefix into both the emitted URL and the local folder.
// GitHub Pages already mounts the artifact root at /<repository>, so flatten
// that local folder while retaining the prefixed URLs in index.html.
const prefixSegments = env.PATHWEAVER_BASE_PATH.split("/").filter(Boolean);
if (prefixSegments.length > 0) {
  const prefixedRoot = path.join(exportRoot, ...prefixSegments);
  const prefixedAssets = path.join(prefixedRoot, "_next");
  try {
    await access(prefixedAssets);
    await rename(prefixedAssets, path.join(exportRoot, "_next"));
    await rm(prefixedRoot, { recursive: true, force: true });
  } catch {
    // A future Vinext release may already emit the GitHub Pages layout.
  }
}

let exportComplete = false;
try {
  const html = await readFile(path.join(exportRoot, "index.html"), "utf8");
  await access(path.join(exportRoot, "_next"));
  exportComplete = html.includes("PathWeaver-Mat 证据链工作台");
} catch {
  exportComplete = false;
}

// Vinext 1.0.0-beta.2 can hit a libuv closing assertion on Windows after it
// has fully emitted output. Linux GitHub runners must still return code 0.
if (code !== 0 && !(process.platform === "win32" && exportComplete)) {
  console.error(`Static export failed${signal ? ` (${signal})` : ""}.`);
  process.exit(code ?? 1);
}
if (code !== 0) {
  console.warn("Accepted verified static output after the known Windows shutdown assertion.");
}

await writeFile(path.join(exportRoot, ".nojekyll"), "\n");
console.log(
  `GitHub Pages artifact ready: dist/client (basePath=${env.PATHWEAVER_BASE_PATH || "/"})`,
);
