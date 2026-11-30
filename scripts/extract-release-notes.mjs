import fs from "node:fs";
import path from "node:path";

function arg(name, fallback) {
  const i = process.argv.indexOf(`--${name}`);
  return i !== -1 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}

const tag = (arg("tag") || process.env.GITHUB_REF_NAME || "").replace(/^v/, "").trim();
const changelogPath = path.resolve("CHANGELOG.md");

if (!/^\d+\.\d+\.\d+$/.test(tag)) {
  console.error("A stable release version is required, for example --tag v0.1.9.");
  process.exit(1);
}

if (!fs.existsSync(changelogPath)) {
  console.error("No CHANGELOG.md found.");
  process.exit(1);
}

const content = fs.readFileSync(changelogPath, "utf8");
const escapedTag = tag.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const regex = new RegExp(`(?:^|\\n)##[ \\t]+\\[v?${escapedTag}\\][^\\n]*\\n([\\s\\S]*?)(?=\\n##[ \\t]|$)`, "i");
const match = content.match(regex);

if (match && match[1].trim()) {
  const notes = match[1].trim();
  const persian = notes.match(/<div dir="rtl">([\s\S]*?)<\/div>/)?.[1] || "";
  const english = notes.match(/<div dir="ltr">([\s\S]*?)<\/div>/)?.[1] || "";
  if (!/[\u0600-\u06ff]/.test(persian) || !/[a-zA-Z]/.test(english)) {
    console.error(`Release ${tag} must include Persian (rtl) and English (ltr) notes.`);
    process.exit(1);
  }
  fs.writeFileSync("RELEASE_NOTES.md", notes + "\n", "utf8");
  console.log(`Extracted release notes for ${tag} into RELEASE_NOTES.md`);
} else {
  console.error(`No specific release notes found in CHANGELOG.md for version ${tag}.`);
  process.exit(1);
}
