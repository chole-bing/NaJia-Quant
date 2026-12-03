/* 反例测试 · 看板 F 折减横幅（R46）
 *
 * 靶子：probe_banner.js 的 render() 是纯函数，四种输入必须给出四种**不同**结论，
 * 尤其「取不到」这一类绝不许回落到写死的旧数字（300/240）。
 *
 * 用法：node scripts/selftest_probe_banner.mjs <fixture.json>
 * fixture.json 由 `python -c "from ui.api import probe_api; ..."` 生成，是真实接口输出。
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const QUANT = path.resolve(__dirname, '..');

globalThis.document = undefined;                       // 别让模块自动去摸 DOM
const mod = await import(pathToFileURL(path.join(QUANT, 'ui', 'static', 'probe_banner.js')).href);
const { render } = globalThis.ProbeBanner || mod.ProbeBanner;

const fixturePath = process.argv[2] || path.join(QUANT, 'state', 'loop', 'probe_api_latest_46.json');
const real = JSON.parse(fs.readFileSync(fixturePath, 'utf8'));

const results = [];
function check(name, fn) {
  try {
    const note = fn();
    results.push([name, true, String(note).slice(0, 120)]);
  } catch (e) {
    results.push([name, false, `${e.name}: ${e.message}`.slice(0, 160)]);
  }
}
function must(cond, msg) { if (!cond) { throw new Error(msg); } }

// C1 真数据：P11 红，dry_days 必须与 facts 一致，且文字里不许出现旧的 300/240
check('C1 真报告→数字来自 facts', () => {
  must(real.ok === true, 'fixture 本身应 ok=true');
  const out = render(real);
  const n = real.banner.numbers;
  must(out.tone === 'danger', `tone 应为 danger，实际 ${out.tone}`);
  must(out.text.includes(String(n.dry_days)), `文字缺 dry_days=${n.dry_days}`);
  must(out.text.includes(String(n.overdue)), `文字缺 overdue=${n.overdue}`);
  must(!out.text.includes('超期 240'), '文字里仍有写死的旧数「超期 240」');
  return `${n.dry_days}日/超期${n.overdue}`;
});

// C2 接口说 ok=false（没有报告）：必须 unknown，且不许出现任何天数
check('C2 无报告→unknown且无数字', () => {
  const out = render({ ok: false, message: '取不到探针报告：目录不存在', source: 'x' });
  must(out.tone === 'unknown', `tone 应为 unknown，实际 ${out.tone}`);
  must(out.text.includes('无法判定'), '文字没写「无法判定」');
  must(!/\d{3}\s*个交易日/.test(out.text), '无报告时竟然出现了「N 个交易日」');
  return out.text.slice(0, 40);
});

// C3 有报告但缺 facts（老版本探针）：unknown，不许拿中文里的数凑
check('C3 缺facts→拒绝凑数', () => {
  const out = render({ ok: true, source: 'p.json', banner: { tone: 'danger', numbers: null, text: '超期 240' } });
  must(out.tone === 'unknown', `tone 应为 unknown，实际 ${out.tone}`);
  must(!out.text.includes('240'), '把 banner.text 里的旧数照抄出来了');
  return out.text.slice(0, 40);
});

// C4 垃圾输入：不许抛，必须 unknown
check('C4 空payload→不抛异常', () => {
  const out = render({});
  must(out.tone === 'unknown', `tone 应为 unknown，实际 ${out.tone}`);
  return out.text.slice(0, 40);
});

console.log('='.repeat(72));
let bad = 0;
for (const [name, ok, note] of results) {
  if (!ok) bad++;
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name.padEnd(26)} ${note}`);
}
console.log('='.repeat(72));
console.log(`合计 ${results.length} 条：PASS ${results.length - bad} / FAIL ${bad}`);
fs.writeFileSync(path.join(QUANT, 'state', 'loop', 'selftest_probe_banner_46.json'),
  JSON.stringify({ results: results.map(([c, p, n]) => ({ case: c, pass: p, note: n })),
                   pass: results.length - bad, fail: bad }, null, 1), 'utf8');
process.exit(bad === 0 ? 0 : 1);
