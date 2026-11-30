import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

const script = fileURLToPath(new URL("./extract-release-notes.mjs", import.meta.url));

function extract(t, tag, changelog) {
  const cwd = mkdtempSync(path.join(tmpdir(), "duckbridge-notes-"));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  if (changelog !== undefined) writeFileSync(path.join(cwd, "CHANGELOG.md"), changelog);
  const result = spawnSync(process.execPath, [script, "--tag", tag], { cwd, encoding: "utf8" });
  const output = path.join(cwd, "RELEASE_NOTES.md");
  return { ...result, notes: existsSync(output) ? readFileSync(output, "utf8") : null };
}

test("extracts only the selected bilingual version with LF or CRLF", (t) => {
  for (const newline of ["\n", "\r\n"]) {
    const changelog = ["# Changes", "## [0.1.9] - 2026-11-30", '<div dir="rtl">', "بهبود پایداری", "</div>", '<div dir="ltr">', "Improve reliability", "</div>", "## [0.1.8]", "Old changes"].join(newline);
    const result = extract(t, "v0.1.9", changelog);
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.notes, /بهبود پایداری/);
    assert.match(result.notes, /Improve reliability/);
    assert.doesNotMatch(result.notes, /Old changes/);
  }
});

test("rejects missing version, changelog, and either missing translation", (t) => {
  for (const [tag, changelog] of [
    ["v0.1.9", undefined],
    ["v0.1.9", "## [0.1.8]\nOld changes"],
    ["v0.1.9", '## [0.1.90]\n<div dir="rtl">تغییرات</div>\n<div dir="ltr">Changes</div>'],
    ["", "## [0.1.9]\nNotes"],
    ["v0.1.9", '## [0.1.9]\n<div dir="ltr">English only</div>'],
    ["v0.1.9", '## [0.1.9]\n<div dir="rtl">فقط فارسی</div>'],
  ]) {
    const result = extract(t, tag, changelog);
    assert.notEqual(result.status, 0);
    assert.equal(result.notes, null);
  }
});
