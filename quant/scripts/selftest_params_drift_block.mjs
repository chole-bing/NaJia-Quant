/**
 * params 页「未上台面 N 项」横幅的渲染自测（r48 新增）。
 *
 * 为什么要有：这段横幅的判据是「真源里有、页面上没入口」的参数数量（实测 40 项）。
 * 它不在任何 Python 验收里，改坏了没人会发现——页面只会安静地少一段话。
 * 所以用 node 直接把 renderDrift 抽出来跑三种输入：
 *   P1 有 src_only 40 项 → 必须出现「未上台面 40 项」且渲染 40 个 <code>
 *   P2 src_only 为空     → 不出现该块（不许显示「未上台面 0 项」这种噪音）
 *   P3 有 mismatch       → 仍然报「真源漂移」（不许因为加了新块把旧块吞掉）
 *
 * 跑法：node scripts/selftest_params_drift_block.mjs   期望 exit=0
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const html = fs.readFileSync(path.join(ROOT, "ui/static/pages/params.html"), "utf8");
const fn = html.match(/function renderDrift[\s\S]*?\n}/);
if (!fn) {
  console.error("FAIL 找不到 renderDrift（页面结构变了？）");
  process.exit(1);
}

const esc = (x) => String(x).replace(/[<>&"]/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;" }[c]));

function render(drift) {
  const box = { hidden: false, innerHTML: "" };
  const $ = (id) => (id === "drift" ? box : null);
  const run = new Function("esc", "$", fn[0] + ";renderDrift(__cfg);");
  // renderDrift 内部读 cfg.drift，这里用参数注入
  const cfg = { drift };
  new Function("esc", "$", "cfg", fn[0] + ";renderDrift(cfg);")(esc, $, cfg);
  return box;
}

let bad = 0;
const cases = [];

// P1 40 项未上台面
const p1 = render({ mismatch: [], ui_only: [], src_only: Array.from({ length: 40 }, (_, i) => ({ src: "anomaly.p" + i })) });
cases.push(["P1 40 项未上台面 → 出现该块", p1.innerHTML.includes("未上台面 40 项")]);
cases.push(["P1 渲染 40 个 <code>", (p1.innerHTML.match(/<code>/g) || []).length === 40]);

// P2 空 src_only
const p2 = render({ mismatch: [], ui_only: [], src_only: [] });
cases.push(["P2 无缺口 → 不显示该块", !p2.innerHTML.includes("未上台面") && p2.hidden === true]);

// P3 有 mismatch
const p3 = render({ mismatch: [{ key: "commission_rate", ui_value: 0.00025, src_value: 0.0003, src: "cost" }], ui_only: [], src_only: [] });
cases.push(["P3 有漂移 → 仍报「真源漂移 1 项」", p3.innerHTML.includes("真源漂移 1 项")]);

for (const [name, ok] of cases) {
  console.log(`[${ok ? "OK " : "MIS"}] ${name}`);
  if (!ok) bad++;
}
console.log(`\n控制组 ${cases.length - bad}/${cases.length}`);
process.exit(bad === 0 ? 0 : 1);
