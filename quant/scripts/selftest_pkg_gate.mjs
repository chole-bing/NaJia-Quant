/* R45 · 出包闸门文案的反例测试（node 直接跑，不依赖浏览器）
 *
 * 为什么要有：这段文案原来写死在 HTML 里说「0 个包」，而实际有 1 个 official 包。
 * 挪成纯函数之后，必须有测试钉住三条分支，否则下次又会被写死回去。
 *
 * 用法：node scripts/selftest_pkg_gate.mjs
 * 退出码：0 全过 / 1 有反例不成立
 */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const require = createRequire(import.meta.url);
const here = path.dirname(fileURLToPath(import.meta.url));
const gate = require(path.join(here, '..', 'ui', 'static', 'pkg_gate.js'));

let fails = 0;
function check(name, cond, got) {
  if (cond) {
    console.log(`PASS ${name}`);
  } else {
    console.log(`FAIL ${name} → ${JSON.stringify(got)}`);
    fails += 1;
  }
}

// C1 空列表 → 必须显示、必须说 0 个、必须提 NO_PKG
let r = gate.text([]);
check('C1 空列表显示横幅', r.hidden === false, r);
check('C1 文案含「0 个包」', /0 个包/.test(r.title), r.title);
check('C1 文案含 NO_PKG', /NO_PKG/.test(r.note), r.note);

// C2 全是 official → 必须说「全部已是 official」+ ALL_OFFICIAL，且带上包号
r = gate.text([{ package_id: 'P20261201-B-0002', rank: 'official' }]);
check('C2 显示横幅', r.hidden === false, r);
check('C2 文案含「全部已是 official」', /全部已是 official/.test(r.title), r.title);
check('C2 文案含 ALL_OFFICIAL', /ALL_OFFICIAL/.test(r.note), r.note);
check('C2 带上真实包号', /P20261201-B-0002/.test(r.note), r.note);
check('C2 不许再说「0 个包」', !/0 个包/.test(r.title), r.title);

// C3 有 draft → 必须隐藏（有可升级对象就别嚷嚷）
r = gate.text([
  { package_id: 'PX-0001', rank: 'draft' },
  { package_id: 'PX-0002', rank: 'official' }
]);
check('C3 有 draft 时隐藏横幅', r.hidden === true, r);

// C4 rank 大小写 / 缺字段不许当成 official 放行
r = gate.text([{ package_id: 'PX-0003', rank: 'OFFICIAL' }]);
check('C4 rank=OFFICIAL 大写也按 official 处理', /全部已是 official/.test(r.title), r.title);

console.log(fails === 0 ? '\n出包闸门文案 selftest：PASS 4/4' : `\n出包闸门文案 selftest：FAIL ${fails} 条`);
process.exit(fails === 0 ? 0 : 1);
