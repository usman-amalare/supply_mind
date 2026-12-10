/**
 * Fail if generated TypeScript contracts differ from the committed artifact.
 * Used by `npm run check:api` and CI drift detection.
 */
import { readFileSync, unlinkSync, existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const committed = resolve(root, "src/api/schema.d.ts");
const generated = resolve(root, "src/api/schema.d.ts.generated");

function normalize(text) {
  return text.replace(/\r\n/g, "\n");
}

if (!existsSync(committed)) {
  console.error("Missing committed schema:", committed);
  process.exit(1);
}
if (!existsSync(generated)) {
  console.error("Missing generated schema:", generated);
  process.exit(1);
}

const left = normalize(readFileSync(committed, "utf8"));
const right = normalize(readFileSync(generated, "utf8"));
unlinkSync(generated);

if (left !== right) {
  console.error(
    "TypeScript API contract drift detected. Run: npm run generate:api && commit src/api/schema.d.ts",
  );
  process.exit(1);
}

console.log("TypeScript API contract matches docs/openapi.json");
