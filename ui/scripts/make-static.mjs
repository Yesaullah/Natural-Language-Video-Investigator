// LOCAL ADDITION (see LOCAL_CHANGES.md). Turns the TanStack Start SPA build (.output/public)
// into a plain static folder: copies it to <outDir> and publishes _shell.html as index.html.
// Usage: node scripts/make-static.mjs dist
import { cpSync, existsSync, rmSync, copyFileSync } from "node:fs";
import { join } from "node:path";

const out = process.argv[2] ?? "dist";
const src = ".output/public";
if (!existsSync(join(src, "_shell.html"))) {
  console.error(`missing ${src}/_shell.html: run the build with spa.enabled first`);
  process.exit(1);
}
rmSync(out, { recursive: true, force: true });
cpSync(src, out, { recursive: true });
copyFileSync(join(out, "_shell.html"), join(out, "index.html"));
rmSync(join(out, "server"), { recursive: true, force: true }); // empty dir nitro leaves behind
console.log(`static bundle written to ${out}/ (index.html from _shell.html)`);
