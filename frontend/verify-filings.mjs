// Verify the actual production output. The server can retain old assets after a deploy.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import assert from "node:assert/strict";

const dir = join("dist", "assets");
const files = readdirSync(dir).filter(f => f.endsWith(".js"));
const filings = [
  "湘ICP备2026061320号-1",
  "https://beian.miit.gov.cn/",
  "湘公网安备43018102000777号",
  "https://beian.mps.gov.cn/#/query/webSearch?code=43018102000777",
  "/beian-icon.png",
];
const found = files.some(file => {
  const js = readFileSync(join(dir, file), "utf8");
  return filings.every(value => js.includes(value));
});
assert(found, "官网构建产物缺少双备案号码、链接或图标引用，请检查页脚");
const icon = readFileSync("dist/beian-icon.png");
assert(icon.subarray(0, 8).toString("hex") === "89504e470d0a1a0a", "公安备案图标无效");
console.log("官网 ICP、公安备案链接与图标检查通过");
