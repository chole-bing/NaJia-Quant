/* R47 · 作业历史「陈旧失败 / rejected」判定的反例测试（node 直接跑）
 *
 * 为什么要有：BOARD-STALE-FAILREG 挂 3 轮的原因是「看板只显示最后一次作业状态」，
 * 于是 3 天前的 404 与 1 分钟前真挂掉长得一样，而 `rejected`（跑批独占被拒）
 * 也被涂成红色故障。挪成纯函数后必须用测试钉住这几条，否则下次又会被写死回去。
 *
 * 用法：node scripts/selftest_job_history.mjs
 * 退出码：0 全过 / 1 有反例不成立
 */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const require = createRequire(import.meta.url);
const here = path.dirname(fileURLToPath(import.meta.url));
const lib = require(path.join(here, '..', 'ui', 'static', 'job_history.js'));

let fails = 0;
function check(name, cond, got) {
  if (cond) {
    console.log(`PASS ${name}`);
  } else {
    console.log(`FAIL ${name} → ${JSON.stringify(got)}`);
    fails += 1;
  }
}

// 固定「现在」= 2026-12-01 18:00，让年龄可算
const NOW = Date.parse('2026-12-01T18:00:00');

function rec(action, status, started_at, extra) {
  const r = {
    action,
    status_effective: status,
    last: Object.assign({ action, status, started_at, job_id: `${action}-${status}`,
                          exit_code: status === 'success' ? 0 : 3 }, extra || {}),
    last_success_at: (extra && extra.last_success_at) || null,
    last_success_age_hours: null,
    fail_count: (extra && extra.fail_count) || (status === 'failed' ? 1 : 0)
  };
  return r;
}

// ── 1 陈旧失败：3 天前 failed，此后未再运行 ──────────────────────────────
{
  const ba = {
    'b/package': rec('b/package', 'failed', '2026-11-28T18:00:00',
      { last_success_at: '2026-11-20T10:00:00', fail_count: 2 })
  };
  const s = lib.summarize(ba, ['b/package'], NOW);
  const r = s.rows[0];
  check('1a 3 天前失败被标 stale', r.stale === true, r);
  check('1b tone 仍是 danger（不许因为旧就洗白）', r.tone === 'danger', r.tone);
  check('1c 年龄约 72 小时', Math.abs(r.age_hours - 72) < 0.5, r.age_hours);
  check('1d note 明说「陈旧」+「此后未再运行」',
    /陈旧失败/.test(r.note) && /此后未再运行/.test(r.note), r.note);
  check('1e note 带上次成功时间', /上次成功/.test(r.note), r.note);
  check('1f 摘要头行说陈旧条数', /陈旧/.test(lib.headline(s)), lib.headline(s));
}

// ── 2 新鲜失败：1 小时前 ────────────────────────────────────────────────
{
  const ba = { 'a/run': rec('a/run', 'failed', '2026-12-01T17:00:00') };
  const s = lib.summarize(ba, ['a/run'], NOW);
  const r = s.rows[0];
  check('2a 1 小时前失败不算 stale', r.stale === false, r);
  check('2b note 说「最近一次失败」', /最近一次失败/.test(r.note), r.note);
  check('2c 年龄文本是小时', /小时前/.test(r.age_text), r.age_text);
}

// ── 3 rejected 不是故障 ────────────────────────────────────────────────
{
  const ba = { 'a/run': rec('a/run', 'rejected', '2026-12-01T07:56:25') };
  const s = lib.summarize(ba, ['a/run'], NOW);
  const r = s.rows[0];
  check('3a rejected → tone=warn（不是 danger）', r.tone === 'warn', r.tone);
  check('3b rejected 不计入 n_fail', s.n_fail === 0, s.n_fail);
  check('3c rejected 单列计数', s.n_rejected === 1, s.n_rejected);
  check('3d note 明说「不是故障」', /不是故障/.test(r.note), r.note);
}

// ── 4 反例控制组：把 3 天前失败当「刚刚失败」必须能被识别为错 ────────────
{
  // 老实现的口径：只看 status，不看时间 → 会把它渲染成新鲜失败
  const oldLogicWouldSay = 'failed';
  const ba = { 'b/package': rec('b/package', 'failed', '2026-11-28T18:00:00') };
  const s = lib.summarize(ba, ['b/package'], NOW);
  const r = s.rows[0];
  check('4a 控制组：老口径只给 failed，新口径必须补出 stale',
    oldLogicWouldSay === 'failed' && r.stale === true, { old: oldLogicWouldSay, stale: r.stale });
  check('4b 控制组：新口径的 age_hours 必须能让「3 天前」与「1 分钟前」分开',
    r.age_hours > 24, r.age_hours);
}

// ── 5 从未运行 / 无记录 ────────────────────────────────────────────────
{
  const s = lib.summarize({}, ['c/answer'], NOW);
  const r = s.rows[0];
  check('5a 无记录 → status=none', r.status === 'none', r.status);
  check('5b 无记录 → tone=t3', r.tone === 't3', r.tone);
  check('5c 无记录 → 年龄文本「从未运行」', r.age_text === '从未运行', r.age_text);
  check('5d 无记录 → note 明说从未运行过', /从未运行过/.test(r.note), r.note);
  check('5e 只有无记录时不算 open', s.open === false, s.open);
}

// ── 6 排序：陈旧的排最前 ───────────────────────────────────────────────
{
  const ba = {
    'c/answer': rec('c/answer', 'success', '2026-12-01T17:30:00'),
    'b/package': rec('b/package', 'failed', '2026-11-25T10:00:00'),
    'a/run': rec('a/run', 'failed', '2026-12-01T17:50:00'),
    'a/stop': rec('a/stop', 'rejected', '2026-12-01T17:55:00')
  };
  const s = lib.summarize(ba, ['a/run', 'a/stop', 'b/package', 'c/answer'], NOW);
  check('6a 陈旧失败排第一', s.rows[0].action === 'b/package', s.rows.map(r => r.action));
  check('6b 新鲜失败排第二', s.rows[1].action === 'a/run', s.rows.map(r => r.action));
  check('6c rejected 排第三（排在真故障之后）', s.rows[2].action === 'a/stop',
    s.rows.map(r => r.action));
  check('6d 成功排最后', s.rows[3].action === 'c/answer', s.rows.map(r => r.action));
  check('6e 有失败时 details 默认展开', s.open === true, s.open);
}

// ── 7 时间解析不了不许编 0 ─────────────────────────────────────────────
{
  const ba = { 'a/task': rec('a/task', 'failed', 'not-a-time') };
  const s = lib.summarize(ba, ['a/task'], NOW);
  check('7a 坏时间 → age_hours=null（不编 0）', s.rows[0].age_hours === null, s.rows[0].age_hours);
  check('7b 坏时间 → 不判 stale（无法证明它旧）', s.rows[0].stale === false, s.rows[0].stale);
}

console.log(fails ? `\n${fails} 条不成立` : '\n全部通过');
process.exit(fails ? 1 : 0);
