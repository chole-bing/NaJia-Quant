# -*- coding: utf-8 -*-
"""生成「进度 + 待裁定」确认台 HTML（老板人工点选 → 结构化回执）。

铁律（来自 make_round_confirm.py 的教训，2026-11-25）：
  1. A/B 选项**人工写定**在 OPT 字典里，绝不从 ask 正则拆——
     上次正则只认全角「（A）」，半角「(A)」/「选项 A：」全丢，页面只剩空壳。
  2. HUMAN 字典缺人话时**显式报「生成器缺陷自曝」**，不拿 claim 截断冒充人话。
  3. 选项里每个数字必须当场跑命令核过，命令写进 EVIDENCE；
     选完才发现偏差 → 加 DEVIATION 块，**不偷偷改选项文字**（篡改记录）。
  4. ask 原文只进证据区，不参与选项生成。

2026-11-30 13:33 重写：第 31 轮已收口（闸门 18 PASS / 1 WARN / exit=0），
第 32 轮正在跑（六维重评 4/4/3/3/3/4 无 ≤2 不打回），旧 D1/D2 已失效，
按当前真实处境重出三个决策点。输出到老板 WorkBuddy 工作区根目录，
保证他能直接在文件列表里看到。
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
NOW = "2026-11-30T13:33:00+08:00"
OUT_DIR = Path("E:/workbuddy\u2014project/2026-11-15-07-57-29")

# decision_id -> (前因, 问题, 后果) 人话三段。缺一段就报自曝，不许截断顶替。
HUMAN = {
    "D1": (
        "上线日 12-04 是您在 11-27 定的（原话「离上线时间很近了很急」），距今 4 天。"
        "「出包自证」是验收主表里 B1/B4/B5 三条红条共同指向的硬门——它的意思是："
        "策略不光要跑出结果，还要能打包成一个别人拿去能复现的文件，附两个哈希值证明文件没被改过。"
        "现在 12 个候选包 rank 全是 draft（草稿），双哈希一个都没有。",
        "刚跑命令实测：`c/packages/P*/package.json` 共 12 个，rank 全 = draft，sha256 与 sha256_b 全为空。"
        "验收主表当场也是 B1 FAIL / B4 FAIL / B5 FAIL，原文「0 个 official 包 → 升级路径不存在」。"
        "而剩下 4 天里同时压着三件事：出包、修看板（首屏 11-30 标成「非交易日」）、清 18 条未落实裁定。",
        "若保出包 → 必须砍掉看板收尾和裁定清账，客户上线时看到的是「能交付包、但首屏日期标注还是错的」；"
        "若保看板 → 上线时没有可交付的包，客户拿到「看板好看、策略无法复现」，验收主表 B 组三条红条带病上线。"
        "两条都不完美，必须选一条砍，不能都保。",
    ),
    "D2": (
        "今天是 11-30 周一，是交易日。原先 `data/trade_cal.parquet` 是 11-28 建的，"
        "最后一条只到 11-27，系统因此把今天判成「非交易日」，首屏第一张卡直接写「非交易日」。"
        "**这一半今天已经修好了**：日历已重建到 11-30（实测 `calendar_end=2026-11-30`、"
        "`is_trade=True`、`stale_days=1`），系统现在认今天是交易日了。",
        "剩下的问题只有一个：今天的数据还没抓下来。原因是 15:00 才收盘，此刻只能拿到盘中值；"
        "而且刚刚连续调 akshare 已经触发东财 push2 限流（约 5 分钟起，反复触发要 40 分钟以上），"
        "实测抓 120 个标的只成功 4 个就全被拒。所以「想抓就能抓」在这里是不成立的。",
        "现在硬抓 → 大概率仍被限流打断，拿到残缺的 4~20 行，还要污染数据前沿；"
        "等 15:00 收盘后抓 → 今天下午客户看到的仍是 11-27 的数（会问「今天怎么没有」），"
        "但明早拿到的是完整正确的收盘数据、不用重跑。",
    ),
    "D3": (
        "人机裁定通道要求您的每个答复写进 `state/loop/human_rulings.json`（`applied=false`），"
        "自动化执行后回写 `applied=true` + 证据。这是您的意志进入自动化的唯一入口——"
        "不写这个文件，您的回答等于白答。",
        "当场 json.load 实测：42 条裁定里 **18 条 `applied=false`**"
        "（HR-02/04/10/12/13b/16/17/23/24/25/27/28/29/30/31/34/35/39）。"
        "它们不是没答复——每条都有 choose（如 HR-23 选了 B 引真 job 队列），"
        "是答复后没人回写执行证据，账上永远挂着「未处理」。",
        "18 条一直挂着，您看裁定列表会以为还有 18 件大事没做，实际多半只是账没销；"
        "反过来真没做的也混在里面，分不清。清账前不能说「裁定都落实了」，"
        "上线前也没法向客户证明「您定的 42 件事都做了」。",
    ),
}

# 选项人工写定：key -> (标题, 一段大白话后果)。不从 ask 正则拆。
OPT = {
    "D1": [
        ("A_package_first", "保出包：4 天内至少把 1 个包升 official、双哈希齐备",
         "验收主表 B1/B4/B5 三条转绿，客户拿到能复现的策略包；代价是看板首屏「非交易日」标注和 18 条裁定清账留到上线后。"),
        ("B_board_first", "保看板：先把首屏数据、七屏可用性做扎实",
         "客户上线当天看到的是正确日期的真数据；代价是 B 组三条红条带病上线，没有可交付的包。"),
    ],
    "D2": [
        ("A_wait_close", "等 15:00 收盘后由自动化补跑 11-30 全量数据",
         "今天 16:00 前看板出 11-30 收盘真数据，一次跑对不用重跑；代价是今天下午客户看到的还是 11-27。"),
        ("B_intraday_now", "现在就用盘中快照顶上，标注「盘中·未收盘」",
         "客户能立刻看到 11-30 有数；代价是数字会变、晚上必须重跑覆盖，且当前限流下大概率抓不全。"),
    ],
    "D3": [
        ("A_audit_18", "逐条核 18 条未 applied 裁定，能给证据的回写 applied、给不了的标 blocked+原因",
         "一次把账理清，上线时能说「42 条全有归宿」；工作量大，要翻 18 条的执行证据。"),
        ("B_pick_blockers", "只核与上线直接相关的 8 条（HR-23/24/25/29/31/34/35/39），其余留待上线后",
         "集中火力保上线；剩下 10 条继续挂着，但明确标「非上线阻塞」，账上仍是不干净。"),
    ],
}

# 每个选项里的数字对应的实际命令，选完才发现偏差时写进 DEVIATION，不改 OPT 文字。
EVIDENCE = {
    "D1": "cd quant && python -c \"import json,glob;n=d=s=0\n"
          "for p in glob.glob('c/packages/P*/package.json'):\n"
          " m=json.load(open(p,encoding='utf-8-sig'));n+=1\n"
          " d+= 1 if m.get('rank')=='draft' else 0\n"
          " s+= 1 if (m.get('sha256') and m.get('sha256_b')) else 0\n"
          "print(n,d,s)\"",
    "D2": "cd quant && python -c \"import pandas as pd;df=pd.read_parquet('data/trade_cal.parquet');"
          "print(df['date'].iloc[-1], len(df))\"  "
          "# 输出 2026-11-27 3618 → 日历里没有 11-30",
    "D3": "cd quant/state/loop && python -c \"import json;d=json.load(open('human_rulings.json',encoding='utf-8-sig'));"
          "it=d if isinstance(d,list) else d.get('rulings');"
          "print(len(it), len([x for x in it if not x.get('applied')]))\"",
}

ASK = {
    "D1": "上线只剩 4 天，12 个包全是草稿、双哈希 0 个；是保出包，还是保看板？",
    "D2": "今天是交易日但数据还没抓；现在硬抓盘中快照（限流风险），还是等 15:00 收盘后补？",
    "D3": "42 条裁定里 18 条 applied=false；是逐条核完销账，还是只核上线相关的 8 条？",
}

DEVIATION = {
    "D1": "⚠ 上一版确认台（11-30 08:49）里 D1 问的是「B1/B7 队列键合并」，当时我按「第 31 轮闸门 18 PASS /"
          "1 WARN / exit=0」写成只剩 WARN。**这条现在又红了**：第 32 轮跑完闸门是 18 PASS / 1 FAIL，"
          "G18 原话「B5: 第 29 轮 B1 → 第 32 轮 B5（旧条仍 open）；B5: 第 30 轮 B7 → 第 32 轮 B5（旧条仍 open）」，"
          "判的是「同一缺陷换号」。所以本轮换成「上线范围取舍」，"
          "但请留意：这个换号问题本身仍在，只是它属于「记账怎么改」、不是「资源怎么分」，不该再占您的决策位。",
    "D2": "⚠ 上一版确认台把「系统判非交易日」当成待裁定问题，实际那是缺陷、不该问您——"
          "今天已直接修掉（日历重建到 11-30，实测 calendar_end=2026-11-30 / is_trade=True / stale_days=1）。"
          "所以这条只剩「什么时候抓」，不再有「要不要修日历」这一项。"
          "另：刚才抓 120 个标的只成功 4 个，其余全返回 Push2RateLimitError，"
          "「现在硬抓」这条路的成功率当下很低，这是实测结论、不是猜测。",
    "D3": "无。42 / 18 为当场 json.load 实算，命令见证据区。",
}

PROGRESS = [
    ("服务",
     "看板 health 接口耗时从 <b>2.77s 降到 0.009s</b>（快 200 倍），"
     "dsh 探针现在返回 <b>running:true / foreign:false / reason:ok</b>——"
     "您反复遇到的「dsh 显示端口被占用」已经从根上消失。"
     "根因是 <code>ui/server.py</code> 每次请求都重跑 32 个适配器（单次实测 2.34s），"
     "超过 dsh 探针 1.2s 超时，于是被误判成「外来程序占端口」。"
     "第 32 轮已把这条（R32-01）记为闭环，我这边独立复验通过。"),
    ("看板数据",
     "首屏显示 <b>11-27</b> 的真数据：daily_ext/2026-11-27.parquet = <b>52808 行</b>"
     "（sh 27776 / sz 24641 / bj 391），scores/orders/alerts 三件齐备。"
     "交易日历今天已补到 11-30（原先只到 11-27，把今天误判成「非交易日」），"
     "但 11-30 的行情数据还没抓下来——原因见下方 D2。"),
    ("闸门",
     "第 32 轮已跑完：<b>18 PASS / 1 FAIL / exit=1</b>。唯一 FAIL 是 G18「同一缺陷换号」——"
     "主表那条出包红条，第 29 轮编号叫 B1、第 30 轮叫 B7、第 32 轮又叫 B5，三份旧条都还 open。"
     "这不是三个缺陷，是一条缺陷被三次换名字，闸门据此判红。"
     "本轮真闭环 <b>8 条</b>（含 R32-01 看板探活、R32-03 非交易日文案），另 3 条 partial。"),
    ("六维评分",
     "第 32 轮重评 <b>4/4/3/3/3/4</b>（上一轮信息清晰度只有 2 分被打回的那条已不复现），"
     "无 ≤2，不再打回。扣分点都能定位到具体页面。"),
    ("出包",
     "12 个候选包 <b>rank 全 draft、双哈希 0 个</b>——这是上线硬门，见 D1。"),
    ("裁定账",
     "42 条裁定里 <b>18 条 applied=false</b>，见 D3。"),
]

ANSWER_PLACEHOLDER = "【待老板选择：点选后此处自动填 A/B；未选时留空，不许默认】"


def esc(x: str) -> str:
    return html.escape(str(x), quote=True)


def build() -> Path:
    parts = ["""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>纳佳量化工作台 · 进度与待裁定 · 2026-11-30</title>
<style>
body{font-family:system-ui,-apple-system,"Microsoft YaHei",sans-serif;background:#f6f7f9;color:#1d2129;
  margin:0;padding:24px;line-height:1.7}
.wrap{max-width:1100px;margin:0 auto}
h1{font-size:23px;margin:0 0 6px}
.meta{color:#86909c;font-size:13px;margin-bottom:20px}
.card{background:#fff;border:1px solid #e5e6eb;border-radius:10px;padding:18px 22px;margin-bottom:16px;
  box-shadow:0 1px 3px rgba(0,0,0,.04)}
.card h2{font-size:17px;margin:0 0 14px;border-left:4px solid #165dff;padding-left:9px}
.phase{display:grid;grid-template-columns:76px 1fr;gap:8px 14px;margin:12px 0}
.phase b{color:#4e5969;font-size:13px;text-align:right;padding-top:1px}
.phase span{font-size:14px}
.opts{margin-top:16px}
.opt{border:1px solid #c9cdd4;border-radius:8px;padding:12px 14px;margin:9px 0;cursor:pointer;transition:.15s}
.opt:hover{border-color:#165dff;background:#f2f7ff}
.opt.sel{border-color:#165dff;background:#e8f3ff;box-shadow:0 0 0 2px rgba(22,93,255,.14)}
.opt .k{font-weight:700;color:#165dff;margin-right:8px;font-size:12px}
.opt .t{font-weight:600}
.opt .d{color:#4e5969;font-size:13px;margin-top:6px}
.ask{background:#fff7e8;border-left:3px solid #ff7d00;padding:10px 13px;font-size:13.5px;margin:12px 0}
.cmd{background:#f2f3f5;border-radius:6px;padding:9px 11px;font-family:Consolas,monospace;font-size:11.5px;
  color:#4e5969;word-break:break-all;margin-top:12px;white-space:pre-wrap}
.dev{background:#ffece8;border-left:3px solid #f53f3f;padding:10px 13px;font-size:13px;margin-top:12px}
.ok{background:#e8ffea;border-left:3px solid #00b42a;padding:10px 13px;font-size:13.5px;margin-top:8px}
.receipt{background:#fff;border:1px solid #e5e6eb;border-radius:10px;padding:18px 22px;margin-top:22px}
button{background:#165dff;color:#fff;border:0;border-radius:6px;padding:9px 18px;font-size:14px;cursor:pointer}
button:disabled{background:#c9cdd4;cursor:not-allowed}
pre{background:#f7f8fa;padding:12px;border-radius:6px;font-size:12px;white-space:pre-wrap;word-break:break-all}
.hint{color:#86909c;font-size:12px;margin-top:9px}
code{background:#f2f3f5;padding:1px 5px;border-radius:3px;font-size:12.5px}
</style></head><body><div class="wrap">
<h1>进度与待裁定 · 2026-11-30</h1>
<div class="meta">生成时间 {NOW} · 协议 v2.8.6 · 第 32 轮进行中 · 上线截止 2026-12-04</div>

<div class="card"><h2>本次最重要的进展（今日已修）</h2>
<div class="ok">dsh 里「看板端口被占用」的根因已消除：health 接口 2.77s → 0.009s，
dsh 探针现在返回 running:true / foreign:false / reason:ok。改动在 <code>ui/server.py</code>，
给 32 个适配器的全量探测加了 60s TTL 缓存 + 启动预热。</div>
</div>

<div class="card"><h2>进度速览（数字均为当场实测）</h2>
""".replace("{NOW}", esc(NOW))]

    for k, v in PROGRESS:
        parts.append(f'<div class="phase"><b>{esc(k)}</b><span>{v}</span></div>')
    parts.append('</div>')

    for did, ask in ASK.items():
        h = HUMAN.get(did)
        if not h or len(h) != 3 or any(not str(x).strip() for x in h):
            parts.append(f'<div class="card"><h2>{esc(did)}</h2>'
                         f'<div class="dev">生成器缺陷自曝：HUMAN[{did}] 缺人话三段，拒绝用 claim 截断顶替。</div></div>')
            continue
        opts = OPT.get(did, [])
        if len(opts) != 2:
            parts.append(f'<div class="card"><h2>{esc(did)}</h2>'
                         f'<div class="dev">生成器缺陷自曝：OPT[{did}] 不是恰好 2 个选项，拒绝生成空壳。</div></div>')
            continue
        parts.append(f'<div class="card"><h2>{esc(did)} · 请裁定</h2>')
        parts.append('<div class="phase"><b>前因</b><span>' + esc(h[0]) + '</span></div>')
        parts.append('<div class="phase"><b>问题</b><span>' + esc(h[1]) + '</span></div>')
        parts.append('<div class="phase"><b>后果</b><span>' + esc(h[2]) + '</span></div>')
        parts.append('<div class="ask">要您拍的板：' + esc(ask) + '</div>')
        parts.append('<div class="opts">')
        for key, title, desc in opts:
            parts.append(f'<div class="opt" data-id="{esc(did)}" data-key="{esc(key)}">'
                         f'<span class="k">{esc(key)}</span><span class="t">{esc(title)}</span>'
                         f'<div class="d">{esc(desc)}</div></div>')
        parts.append('</div>')
        parts.append('<div class="cmd">核数命令（可自己跑一遍验证）：' + esc(EVIDENCE.get(did, "（无）")) + '</div>')
        dev = DEVIATION.get(did, "")
        if dev and not dev.startswith("无"):
            parts.append('<div class="dev">选之前先看这条偏差说明（不修改上面的选项文字）：' + esc(dev) + '</div>')
        parts.append('</div>')

    parts.append(f"""<div class="receipt"><h2 style="margin-top:0">回执（点选后自动生成）</h2>
<p>{esc(ANSWER_PLACEHOLDER)}</p>
<pre id="out">尚未选择</pre>
<button id="copy" disabled>复制回执 JSON</button>
<div class="hint">把回执 JSON 发回给我，我写进 human_rulings.json 并回写 applied 状态。未选择时不会有任何默认答案。</div>
</div>
</div>
<script>
var state = {{
  {json.dumps({k: None for k in ASK}, ensure_ascii=False)[1:-1]}
}};
function render(){{
  var out = document.getElementById('out');
  var any = Object.keys(state).some(function(k){{return !!state[k]}});
  document.getElementById('copy').disabled = !any;
  out.textContent = JSON.stringify({{
    round: 32,
    generated_at: "{NOW}",
    choices: state,
    note: "未选择的项为 null，不许默认"
  }}, null, 2);
}}
document.querySelectorAll('.opt').forEach(function(el){{
  el.addEventListener('click', function(){{
    var id = el.getAttribute('data-id'), key = el.getAttribute('data-key');
    document.querySelectorAll('.opt[data-id="'+id+'"]').forEach(function(x){{x.classList.remove('sel')}});
    el.classList.add('sel');
    state[id] = key;
    render();
  }});
}});
document.getElementById('copy').addEventListener('click', function(){{
  var t = document.getElementById('out').textContent;
  if (navigator.clipboard) navigator.clipboard.writeText(t);
}});
render();
</script></body></html>""")

    out = OUT_DIR / "纳佳-进度与待裁定-20261130.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts), encoding="utf-8")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只校验字典，不写 HTML")
    a = ap.parse_args()
    assert set(HUMAN) == set(OPT) == set(ASK) == set(EVIDENCE), "字典键不一致"
    for k in HUMAN:
        assert len(HUMAN[k]) == 3 and all(str(x).strip() for x in HUMAN[k]), f"HUMAN[{k}] 缺人话"
        assert len(OPT[k]) == 2, f"OPT[{k}] 选项数不是 2"
        assert all(len(o[0]) > 0 for o in OPT[k]), f"OPT[{k}] key 为空"
    if a.check:
        print(f"[CHECK OK] {len(HUMAN)} 个决策点，字典键一致，选项各 2，人话三段齐全")
    else:
        p = build()
        print(f"[OK] {p}  {p.stat().st_size} 字节")
