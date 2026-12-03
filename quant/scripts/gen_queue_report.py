#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 execution_queue.json 渲染成一份给老板看的 HTML（前因/问题/后果三段齐全）。

为什么要有这个脚本：
  2026-11-26 07:37 老板要求「把历史的缺陷全部让自动化任务解决」。
  答应了他，就得让他看得见「到底多少条、卡在哪、几轮能清完」。
  但这 27 条不许手抄 —— 项目已经栽过「选项里写死的数字没核，选完才发现是偏差」。
  所以数据一律从 execution_queue.json 读，本脚本只负责排版，不参与判断。

用法：
  .venv\\Scripts\\python.exe scripts/gen_queue_report.py --write
"""

from __future__ import annotations

import argparse
import html
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
Q = ROOT / "state" / "loop" / "execution_queue.json"
OUT = ROOT.parent / "_AGENT-LOOP" / "06-积压清零计划-20261126.html"

CLS_LABEL = {
    "blocker_pending": ("Blocker 优先", "b-red"),
    "verify_first": ("先核后修", "b-amber"),
    "executable": ("可直接做", "b-blue"),
    "needs_boss": ("需老板本人", "b-purple"),
    "blocked_external": ("等外部资源", "b-gray"),
}
SEV_LABEL = {"blocker": "blocker", "major": "major", "minor": "minor"}


def now() -> str:
    try:
        return subprocess.run(["date", "+%Y-%m-%dT%H:%M:%S%z"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "(取时间失败)"


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    q = json.loads(Q.read_text(encoding="utf-8-sig"))
    items = q["items"]
    c = q["counts"]
    stamp = now()

    by_cls = Counter(x["class"] for x in items)
    order = ["blocker_pending", "verify_first", "executable", "needs_boss", "blocked_external"]
    counts_sorted = [(k, by_cls.get(k, 0)) for k in order if by_cls.get(k)]

    # 每轮吃 6 条 → 几轮清完（needs_boss/blocked_external 不占轮次）
    eatable = by_cls.get("blocker_pending", 0) + by_cls.get("verify_first", 0) + by_cls.get("executable", 0)
    rounds_needed = -(-eatable // 6)  # 向上取整

    # ---- 分类条（纯 CSS，不依赖任何 CDN，file:// 下也能正确渲染）----
    maxv = max(v for _, v in counts_sorted) or 1
    bars = []
    for k, v in counts_sorted:
        label, cls = CLS_LABEL[k]
        pct = v / maxv * 100
        bars.append(f"""    <div class="barrow">
      <div class="barlabel">{esc(label)}</div>
      <div class="bartrack"><div class="barfill {cls}" style="width:{pct:.1f}%"></div></div>
      <div class="barval">{v}</div>
    </div>""")
    bars_html = "\n".join(bars)

    # ---- 27 条明细 ----
    rows = []
    for x in items:
        label, cls = CLS_LABEL[x["class"]]
        extra = ""
        if x.get("merged_from"):
            extra = f'<span class="tag">含 {esc("、".join(x["merged_from"]))}</span>'
        if x.get("id_collision"):
            extra += '<span class="tag tag-warn">编号冲突</span>'
        if x.get("same_defect_reason"):
            extra += '<span class="tag tag-ok">两侧已合并</span>'
        rows.append(f"""      <tr>
        <td class="mono">{esc(x['id'])}</td>
        <td><span class="sev s-{x['severity']}">{esc(SEV_LABEL.get(x['severity'], x['severity']))}</span></td>
        <td><span class="cls {cls}">{esc(label)}</span></td>
        <td class="claim">{esc(x['claim'])}{extra}</td>
      </tr>""")
    rows_html = "\n".join(rows)

    # ---- 三个"两条都留"的编号冲突对照 ----
    # 注意：必须读**原始两文件**，不能从 items 里找。
    # 原因：R16-03 / R16-04 的 frozen 侧已被同根因合并进 R1-15 / R15-02，
    # 在 items 里查不到 —— 曾因此渲染出"(未找到另一侧)"，等于把事实藏了。
    rawF = json.loads((ROOT / "state" / "loop" / "frozen.json").read_text(encoding="utf-8-sig"))
    rawB = json.loads((ROOT / "state" / "loop" / "backlog_frozen.json").read_text(encoding="utf-8-sig"))
    Fmap = {x["id"]: str(x.get("why") or "") for x in rawF["frozen"]}
    Bmap = {x["id"]: str(x.get("claim") or "") for x in rawB["items"]}

    coll = []
    for x in items:
        if x.get("id_original"):
            oid = x["id_original"]
            coll.append((oid,
                         Fmap.get(oid, "(frozen 侧无此 id)"),
                         Bmap.get(oid, "(backlog 侧无此 id)")))
    coll_rows = "\n".join(
        f"""      <tr>
        <td class="mono">{esc(i)}</td>
        <td>{esc(a)}</td>
        <td>{esc(b)}</td>
      </tr>""" for i, a, b in coll
    )

    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>积压清零计划 · 纳佳量化工作台</title>
<style>
  :root {{
    --bg:#f5f6f8; --card:#ffffff; --line:#e5e7eb; --ink:#111827; --ink2:#374151;
    --mute:#6b7280; --faint:#9ca3af;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
    font-family:"Microsoft YaHei","PingFang SC","Segoe UI",system-ui,sans-serif;
    line-height:1.65; font-size:14px; }}
  .wrap {{ max-width:1120px; margin:0 auto; padding:36px 22px 72px; }}
  h1 {{ font-size:25px; margin:0 0 6px; letter-spacing:-.2px; }}
  .sub {{ color:var(--mute); font-size:13px; margin-bottom:26px; }}
  .quote {{ background:#fef3c7; border-left:4px solid #f59e0b; padding:12px 16px;
    border-radius:0 8px 8px 0; margin:0 0 26px; font-size:13.5px; color:#78350f; }}
  .kpis {{ display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin-bottom:30px; }}
  .kpi {{ background:var(--card); border:1px solid var(--line); border-radius:12px;
    padding:16px 18px; }}
  .kpi .n {{ font-size:29px; font-weight:700; letter-spacing:-.5px; line-height:1.15; }}
  .kpi .k {{ font-size:12px; color:var(--mute); margin-top:3px; }}
  .kpi.rd .n {{ color:#b91c1c; }} .kpi.am .n {{ color:#b45309; }}
  .kpi.bl .n {{ color:#1d4ed8; }} .kpi.gr .n {{ color:#047857; }}
  section {{ background:var(--card); border:1px solid var(--line); border-radius:14px;
    padding:24px 24px 20px; margin-bottom:22px; }}
  h2 {{ font-size:16.5px; margin:0 0 4px; }}
  .h2sub {{ font-size:12.5px; color:var(--mute); margin:0 0 18px; }}
  .barrow {{ display:flex; align-items:center; gap:12px; margin-bottom:11px; }}
  .barlabel {{ width:106px; font-size:12.5px; color:var(--ink2); flex:none; }}
  .bartrack {{ flex:1; height:20px; background:#f1f3f6; border-radius:6px; overflow:hidden; }}
  .barfill {{ height:100%; border-radius:6px; }}
  .b-red {{ background:linear-gradient(90deg,#ef4444,#b91c1c); }}
  .b-amber {{ background:linear-gradient(90deg,#f59e0b,#b45309); }}
  .b-blue {{ background:linear-gradient(90deg,#60a5fa,#1d4ed8); }}
  .b-purple {{ background:linear-gradient(90deg,#c084fc,#7e22ce); }}
  .b-gray {{ background:linear-gradient(90deg,#cbd5e1,#94a3b8); }}
  .barval {{ width:32px; text-align:right; font-weight:700; font-size:13px; flex:none; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th {{ text-align:left; font-size:12px; color:var(--mute); font-weight:600;
    padding:9px 10px; border-bottom:2px solid var(--line); white-space:nowrap; }}
  td {{ padding:10px; border-bottom:1px solid #f1f3f6; vertical-align:top; }}
  tr:last-child td {{ border-bottom:none; }}
  .mono {{ font-family:ui-monospace,Consolas,monospace; font-size:12.5px;
    font-weight:600; white-space:nowrap; }}
  .claim {{ color:var(--ink2); line-height:1.6; }}
  .sev {{ font-size:11px; font-weight:700; padding:1px 7px; border-radius:20px; white-space:nowrap; }}
  .s-blocker {{ background:#fee2e2; color:#b91c1c; }}
  .s-major {{ background:#fef3c7; color:#b45309; }}
  .s-minor {{ background:#e5e7eb; color:#4b5563; }}
  .cls {{ font-size:11px; padding:1px 8px; border-radius:20px; font-weight:600; white-space:nowrap; }}
  .tag {{ display:inline-block; font-size:10.5px; padding:0 6px; border-radius:4px;
    background:#eef2ff; color:#3730a3; margin-left:5px; }}
  .tag-warn {{ background:#fee2e2; color:#b91c1c; }}
  .tag-ok {{ background:#d1fae5; color:#065f46; }}
  .warnbox {{ background:#fef2f2; border:1px solid #fecaca; border-radius:10px;
    padding:16px 18px; margin-bottom:18px; }}
  .warnbox h3 {{ margin:0 0 8px; font-size:14px; color:#b91c1c; }}
  .warnbox p {{ margin:0 0 8px; font-size:13px; color:#7f1d1d; }}
  .warnbox p:last-child {{ margin-bottom:0; }}
  .note {{ font-size:12.5px; color:var(--mute); margin-top:14px;
    padding-top:13px; border-top:1px dashed var(--line); }}
  ol,ul {{ margin:6px 0 0; padding-left:20px; font-size:13px; color:var(--ink2); }}
  li {{ margin-bottom:6px; }}
  .foot {{ text-align:center; font-size:12px; color:var(--faint); margin-top:30px; }}
</style>
</head>
<body>
<div class="wrap">

  <h1>积压清零计划</h1>
  <div class="sub">纳佳量化工作台 · 生成于 {esc(stamp)} · 数据源 <code>quant/state/loop/execution_queue.json</code></div>

  <div class="quote">
    <strong>老板原话（2026-11-26 07:37）</strong>：「闭环上线增加到12，增加工作量里程碑增加到3；把历史的缺陷全部让自动化任务解决，而不是拖着再等待了」
  </div>

  <div class="kpis">
    <div class="kpi rd"><div class="n">{len(items)}</div><div class="k">待清缺陷（去重合并后）</div></div>
    <div class="kpi am"><div class="n">{c['by_severity'].get('blocker',0)}</div><div class="k">其中 blocker 级</div></div>
    <div class="kpi bl"><div class="n">{by_cls.get('verify_first',0)}</div><div class="k">需先核真相再动手</div></div>
    <div class="kpi gr"><div class="n">{rounds_needed}</div><div class="k">按新规则预计清空轮数</div></div>
  </div>

  <section>
    <h2>一、这些缺陷现在分五种处境</h2>
    <p class="h2sub">不是所有条目都能"直接开干"。混在一起会让人误以为 27 条都是同一难度。</p>
    {bars_html}
    <div class="note">
      <strong>前因</strong>：原规则是「新增缺陷一律进冻结清单」，本意是别让长尾挤掉主干，实际执行成了「什么都不修」——最久的 <code>R1-07</code> 挂了 10 轮。<br>
      <strong>问题</strong>：清单只记"冻结"，不记"为什么冻结"，于是没人知道哪些是"没空做"、哪些是"做不了"。<br>
      <strong>后果</strong>：现在按处境分五类。<strong>{eatable} 条可进轮次</strong>，{by_cls.get('needs_boss',0)} 条需老板本人，{by_cls.get('blocked_external',0)} 条等外部数据 —— 后两类不许拿"要人等"当免死金牌，必须写清卡在哪。
    </div>
  </section>

  <section>
    <h2>二、一个比积压本身严重十倍的发现</h2>
    <p class="h2sub">建队列时挖出来的，不是设计时就知道的。</p>
    <div class="warnbox">
      <h3>同一个编号，装了两个不同的缺陷</h3>
      <p>两份积压文件有 <strong>13 个 id 同时出现，13 条内容全部不同，0 条相同</strong>。这不是"重复登记"，是同一个号被两个人占着。</p>
      <p><strong>它解释了一件一直查不清的事</strong>：<code>R18-10</code> 原文写着「复核回执把 <code>R16-13</code> 判 closed，但被复核对象一字未改」—— 回执闭掉的是<strong>同号的另一个缺陷</strong>。</p>
      <p><strong>双向后果</strong>：按 id 闭环 → 修一条关两条；按 id 去重 → 静默丢掉 13 条真缺陷。</p>
      <p><strong>处理</strong>：10 条经人工读原文确认是同一件事才合并（两侧原文都留），下面这 3 条<strong>两条都保留</strong>，各自独立待修 —— 宁可多留一条待做项，不许悄悄吃一条。</p>
    </div>
    <table>
      <thead><tr><th style="width:110px">编号</th><th>这一侧说的（frozen）</th><th>另一侧说的（backlog）</th></tr></thead>
      <tbody>
{coll_rows}
      </tbody>
    </table>
    <div class="note">编号归一（一个缺陷一个唯一 id、且永不复用）本身是独立待办，本轮只做到"不再静默丢"。</div>
  </section>

  <section>
    <h2>三、全部 {len(items)} 条清单</h2>
    <p class="h2sub">按处置优先级排序：Blocker 优先 → 先核后修 → 可直接做 → 需老板 → 等外部。实际执行时按此顺序开吃。</p>
    <table>
      <thead><tr><th style="width:96px">编号</th><th style="width:74px">级别</th><th style="width:92px">处置</th><th>问题是什么</th></tr></thead>
      <tbody>
{rows_html}
      </tbody>
    </table>
  </section>

  <section>
    <h2>四、每轮怎么吃（防造假的四条设计）</h2>
    <p class="h2sub">加量最容易发生的事，是把验收也稀释成"跑通就算"。所以量翻 1.5 倍的同时加了四道闸。</p>
    <ol>
      <li><strong>12 条里至少 6 条必须来自队列头部</strong>，且队列条数每轮<strong>严格下降</strong>。只做新活、旧账不动 → 直接判 <code>underload</code> 并在报告首段标红。</li>
      <li><strong>"先核后修"类不算凑数</strong>：{by_cls.get('verify_first',0)} 条怀疑早已修好或曾被误判 closed。核完发现是绿的，只记 <code>already_fixed_at</code>，<strong>不计入 12 条</strong> —— 否则清队列会变成"重跑一遍旧命令就报 7 条闭环"。</li>
      <li><strong>"需老板/等外部"全队列只准 2 条</strong>，且每条必须写「卡在什么 + 本轮替它做了什么」：<code>R15-07</code> 要把待核清单压到最小可判集并生成核验台；<code>R15-02</code> 要产出缺口清单和用现有数据可先做的部分。</li>
      <li><strong>时间盒不动</strong>，仍是 42+8=50 分钟。装载量已经翻 1.5 倍，先证明 42 分钟装得满，再谈要不要扩到 55 分钟。</li>
    </ol>
    <div class="note">
      <strong>核算</strong>：{eatable} 条可进轮次 ÷ 每轮 6 条 = <strong>{rounds_needed} 轮</strong>。同时一轮还要做 3 个里程碑（主营只剩 M5/M6 两个，第 3 个就用队列补）。按每小时一轮，预计 <strong>{rounds_needed} 小时内清空</strong> —— 前提是满载判据真被执行，而不是又一次"20 分钟收工"。
    </div>
  </section>

  <div class="foot">数据由 <code>scripts/build_execution_queue.py</code> 机械合并，本页由 <code>scripts/gen_queue_report.py</code> 从 JSON 渲染 · 重跑可复现</div>

</div>
</body>
</html>
"""

    if not a.write:
        print(f"[干跑] 将写 {OUT}（{len(doc)} 字符）")
        return 0
    OUT.write_text(doc, encoding="utf-8")
    print(f"[写出] {OUT}  {OUT.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
