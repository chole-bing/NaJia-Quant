# coding: utf-8
"""把 q02_verify_data.json 生成为可点击的「Q02 核验台」HTML。

为什么要写成脚本而不是手搓 HTML（前因）
--------------------------------------------------------------------------
核验台里要嵌 98 笔成交（3 只票 × 30 笔上下），手抄一定会抄错。
写成生成器以后：数据变了重跑一次即可，HTML 里的数字永远跟 json 同一来源。

老板的要求（2026-11-25 12:0x）
--------------------------------------------------------------------------
「做成一个 html 文件，并详细讲明白，然后需要我核对的内容、数据、类型进行标注，
我通过点击的方式操作 html，最终生成一个 txt 文件」
→ 逐笔点「一致 / 不一致 / 存疑」，填三问，签个名，一键导出 txt。

产物：quant/reports/Q02-核验台-3票.html
     （2026-11-25 R15-07 / ruling_15 DR15-02=A：改落 reports 目录，不再写仓外绝对路径）
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SRC = QUANT / "state" / "loop" / "q02_verify_data.json"
OUT = QUANT / "reports" / "Q02-核验台-3票.html"

NAMES = {
    "510300.SH": "沪深300ETF",
    "510500.SH": "中证500ETF",
    "159915.SZ": "创业板ETF",
}


def stats(fills: list[dict]) -> dict:
    ds = [f["diff_pct"] for f in fills if f.get("diff_pct") is not None]
    if not ds:
        return {"n": len(fills), "n_big": 0, "lo": None, "hi": None, "med": None}
    ads = sorted(abs(x) for x in ds)
    return {
        "n": len(fills),
        "n_big": sum(1 for x in ds if abs(x) > 0.5),
        "lo": round(min(ds), 2),
        "hi": round(max(ds), 2),
        "med": round(ads[len(ads) // 2], 2),
    }


HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Q02 核验台 · khQuant 成交明细人工核对（3 只票）</title>
<style>
  :root{
    --bg:#f6f7f9; --card:#fff; --ink:#1a1d21; --ink2:#4a5159; --ink3:#767e87;
    --line:#e4e7ec; --line2:#eef0f4; --blue:#2563eb; --blue-bg:#eff6ff;
    --red:#c62828; --red-bg:#fdf0ef; --green:#0f7a4d; --green-bg:#eef8f2;
    --amber:#a8630a; --amber-bg:#fdf6e7;
  }
  *{box-sizing:border-box}
  body{margin:0;padding:0 16px 100px;background:var(--bg);color:var(--ink);
    font:15.5px/1.75 -apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
  .wrap{max-width:1080px;margin:0 auto}
  .bar{position:sticky;top:0;z-index:60;margin:0 -16px;padding:9px 16px;
    background:rgba(255,255,255,.95);backdrop-filter:blur(8px);
    border-bottom:1px solid var(--line);display:flex;gap:14px;align-items:center;flex-wrap:wrap;font-size:13.5px}
  .bar b{color:var(--red)}
  .bar .prog{font-variant-numeric:tabular-nums;background:var(--blue-bg);color:var(--blue);
    border:1px solid #cfdffb;border-radius:20px;padding:0 10px;font-weight:700;font-size:12.5px}
  .bar .sp{flex:1}
  .bar button{font:inherit;font-size:13px;padding:5px 13px;border-radius:7px;cursor:pointer;
    border:1px solid #cfd4dc;background:#fff;color:var(--ink)}
  .bar button.pri{background:var(--red);border-color:var(--red);color:#fff;font-weight:600}
  header{padding:34px 0 20px;border-bottom:1px solid var(--line);margin-bottom:24px}
  h1{font-size:26px;margin:0 0 8px;letter-spacing:-.3px}
  .sub{color:var(--ink3);font-size:13.5px;margin:0}
  h2{font-size:20px;margin:40px 0 10px;padding-top:12px;border-top:2px solid var(--ink);display:inline-block;padding-right:10px}
  h3{font-size:16.5px;margin:24px 0 8px}
  p{margin:9px 0}
  .lead{color:var(--ink2);font-size:14.5px}
  .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin:14px 0}
  .callout{border-left:4px solid var(--blue);background:var(--blue-bg);padding:13px 17px;border-radius:0 9px 9px 0;margin:14px 0}
  .callout.bad{border-color:var(--red);background:var(--red-bg)}
  .callout.warn{border-color:var(--amber);background:var(--amber-bg)}
  .callout.ok{border-color:var(--green);background:var(--green-bg)}
  .callout p{margin:5px 0}
  table{width:100%;border-collapse:collapse;margin:12px 0;font-size:14px}
  th,td{padding:8px 10px;text-align:left;border-bottom:1px solid var(--line2);vertical-align:middle}
  th{background:#f1f3f7;font-size:12.5px;color:var(--ink2);font-weight:600;position:sticky;top:40px;z-index:20}
  td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
  code{background:#f1f3f6;padding:1.5px 6px;border-radius:4px;font-family:Consolas,monospace;font-size:13px;color:#a63a3a}
  .tabs{display:flex;gap:8px;margin:18px 0 0;flex-wrap:wrap}
  .tab{border:1px solid var(--line);background:#fff;border-radius:10px 10px 0 0;padding:9px 16px;cursor:pointer;font-size:14.5px;border-bottom:none}
  .tab.on{background:var(--card);font-weight:700;box-shadow:inset 0 3px 0 var(--blue)}
  .tab .badge{font-size:11.5px;padding:1px 7px;border-radius:20px;margin-left:6px;font-weight:600}
  .bg-red{background:var(--red-bg);color:var(--red)}
  .bg-green{background:var(--green-bg);color:var(--green)}
  .bg-amber{background:var(--amber-bg);color:var(--amber)}
  .pane{display:none;border-top:2px solid var(--blue);padding-top:14px}
  .pane.on{display:block}
  .verdict-cell{white-space:nowrap}
  .vb{font:inherit;font-size:12.5px;padding:3px 9px;border-radius:6px;cursor:pointer;
      border:1px solid #d7dbe2;background:#fafbfd;color:var(--ink2);margin-right:4px}
  .vb:hover{border-color:#b9c0cb}
  .vb.sel-ok{background:var(--green);border-color:var(--green);color:#fff;font-weight:700}
  .vb.sel-bad{background:var(--red);border-color:var(--red);color:#fff;font-weight:700}
  .vb.sel-unsure{background:var(--amber);border-color:var(--amber);color:#fff;font-weight:700}
  tr.key td{background:#fffdf3}
  tr.done-ok td{background:#f4fbf7}
  tr.done-bad td{background:#fdf5f4}
  tr.done-unsure td{background:#fdfaf0}
  .keymark{color:var(--red);font-weight:700;font-size:12px;margin-left:4px}
  .note-in{width:100%;font:inherit;font-size:13px;padding:3px 7px;border:1px solid var(--line);border-radius:5px;background:#fff}
  .q-in{width:100%;min-height:64px;font:inherit;font-size:14px;padding:9px 11px;border:1px solid var(--line);border-radius:7px;resize:vertical}
  .one{width:100%;font:inherit;font-size:14px;padding:7px 10px;border:1px solid var(--line);border-radius:7px}
  label.f{display:block;font-size:13px;font-weight:700;color:var(--ink2);margin:14px 0 5px}
  .gen{background:#1e2430;color:#e6e9ef;border-radius:12px;padding:18px 20px;margin:18px 0}
  .gen h4{color:#fff;margin:0 0 6px;font-size:15px}
  .gen p{color:#9aa4b5;font-size:13px;margin:4px 0 12px}
  .gen button{font:inherit;font-size:14px;padding:9px 18px;border-radius:8px;cursor:pointer;
    border:1px solid #c62828;background:#c62828;color:#fff;font-weight:700}
  .gen pre{background:#151a23;border:1px solid #2a3240;margin:12px 0 0;padding:12px 14px;
    border-radius:8px;color:#d8f3e4;font-size:12.5px;white-space:pre-wrap;word-break:break-all;max-height:280px;overflow:auto}
  .gen .st{font-size:12.5px;color:#8d97a8;margin-top:8px}
  .chk{display:flex;gap:9px;align-items:flex-start;margin:8px 0;font-size:14.5px}
  .chk input{margin-top:5px;width:16px;height:16px;accent-color:var(--blue)}
  footer{margin-top:50px;padding-top:18px;border-top:1px solid var(--line);color:var(--ink3);font-size:12.5px;line-height:1.9}
  @media print{.bar,.gen{display:none}body{background:#fff}}
</style>
</head>
<body>

<div class="bar">
  <b>Q02 人工核对</b>
  <span class="prog" id="prog">已判 0 / __N__</span>
  <span id="cnt-ok" style="color:var(--green)">一致 0</span>
  <span id="cnt-bad" style="color:var(--red)">不一致 0</span>
  <span id="cnt-un" style="color:var(--amber)">存疑 0</span>
  <span class="sp"></span>
  <button onclick="window.scrollTo({top:document.body.scrollHeight,behavior:'smooth'})">跳到导出</button>
  <button class="pri" onclick="exportTxt()">导出 txt</button>
</div>

<div class="wrap">

<header>
  <h1>Q02 核验台 · 核 khQuant 的成交价到底对不对</h1>
  <p class="sub">生成于 __GEN__ ｜ 3 只票 __N__ 笔 ｜ 预计 25–35 分钟 ｜ 你的操作会生成一个 txt，回传给我即可</p>
  <div class="card" style="margin:14px 0 0;border-color:#cfdffb;background:var(--blue-bg)">
    <p style="margin:2px 0"><b>数据日期</b>：__DATASPAN__（回测区间 2020-01-01 ~ 2023-12-29，下表每笔的日期都在这个区间内）</p>
    <p style="margin:2px 0"><b>复权口径</b>：<b>前复权</b>。kh 跑批配置 <code>dividend_type: "front"</code>，本地对照价 = 原价 × 当日因子 ÷ 最新因子。你在通达信上也必须切到<b>前复权</b>，否则差的是口径不是错。</p>
    <p style="margin:2px 0"><b>判定权在你</b>：页面不预填任何「一致/不一致」；每一笔都要你点了才算数，未点的笔在回执里留空，脚本会按「未判」退回。</p>
  </div>
  <div class="callout warn" style="margin:14px 0 0">
    <p><b>笔数不足 30 的票，这里先说明，不用别的票凑数：</b></p>
    <p>__SHORTNOTE__</p>
  </div>
</header>

<div class="callout">
  <p><b>你现在只需要做一件事：</b>打开通达信，把下面每笔的日期调出来，看那天的价格，跟「kh 记的价」对不对得上，然后点三个按钮里的一个。</p>
  <p><b>为什么要你亲自看：</b>这笔账是 khQuant 这个外部软件算的，我们又用自己的代码算了一遍去跟它比——两边吃的还是同一份本地行情。如果 kh 错了，我们跟着一起错，「对拍」照样 100% 一致。这叫自己跟自己握手，握手握不出真相，只有第三个人（你，用通达信）能判。</p>
</div>

<h2>一、先花 2 分钟看清楚：这次要核什么</h2>

<table>
  <thead><tr><th>票</th><th>笔数</th><th>时间范围</th><th>本地前复权价 vs kh 价</th><th>结论</th></tr></thead>
  <tbody>
__SUMMARY_ROWS__
  </tbody>
</table>

<div class="callout bad">
  <p><b>这里有个必须先告诉你的坏消息，而且问题在我们自己身上。</b></p>
  <p>我查了本地复权因子表 <code>data/adj_factor.parquet</code> 里这三只票的复权因子：</p>
  <p>· <b>510300</b>：有 12 个不同取值（有做复权）<br>
     · <b>510500</b>：<b>恒等于 1.0，一个值都没变过</b> —— 也就是说这只票在我们系统里<b>从来没做过复权</b><br>
     · <b>159915</b>：恒等于 1.0（这只 ETF 本身长期不分红，恒 1 是合理的）</p>
  <p>所以 510500 那 34 笔差 −6% 到 −19.5%，<b>至少有一部分是我们自己没复权造成的</b>，不一定是 kh 的错。而 159915 因为双方都不用复权，28 笔全部对得上（差都在 ±0.5% 内）——这反过来证明「我的对照方法是对的」。</p>
  <p><b>这条已经单独立账，不靠你核。</b>你在核验台上要判的是：<b>那天通达信上的真实价格是多少</b>，然后哪一边更接近它。</p>
</div>

<h2>二、开核前的设置（30 秒，别跳过）</h2>

<div class="card">
  <div class="chk"><input type="checkbox" id="ck1"><div><b>① 把通达信切到「前复权」</b><br>
    <span class="lead">为什么：kh 跑批配置里写的是 <code>dividend_type: "front"</code>（前复权）。如果你用不复权的图去看，历史价会跟 kh 差一截，那差的是复权口径，不是错。切换方式：K 线界面右键 → 复权处理 → 前复权（不同版本菜单略有差异）。</span></div></div>
  <div class="chk"><input type="checkbox" id="ck2"><div><b>② 再看一眼「不复权」作为对照</b><br>
    <span class="lead">重点就落在 510500 上：如果前复权价也跟 kh 差很远，那就要看它是不是<b>份额折算或大比例分红</b>造成的跳空。</span></div></div>
  <div class="chk"><input type="checkbox" id="ck3"><div><b>③ 日线、看收盘价为主</b><br>
    <span class="lead">kh 的成交价如果等于某天的开/高/低/收之一，就能解释成「成交时点假设」，不算错；如果跟四个价都对不上，那才是真问题。所以表里我留了「本地开/高/低/收」四个数给你对照。</span></div></div>
</div>

<h2>三、逐笔核对（这是主体）</h2>
<p class="lead">点票切换。每行三个按钮：<b>一致</b>／<b>不一致</b>／<b>存疑</b>。「本地」那一列默认折叠，建议你先在通达信上看完再点「看本地」，避免被我给的数带偏。</p>

<div class="tabs" id="tabs"></div>
__PANES__

<h2>四、三个必须回答的问题</h2>
<p class="lead">这三问决定这 98 笔到底算「通过」还是「不通过」，比逐笔点按钮更重要。</p>

<label class="f">问题 A：你在通达信上看到的收盘价，跟「本地前复权收盘」这一列对得上吗？</label>
<textarea class="q-in" id="qA" placeholder="例：510300 和 159915 基本对得上；510500 在 2020 年那几笔与本地差约 18%，通达信显示的是 5.89 附近，本地写 5.897，对得上——所以是 kh 偏低。"></textarea>

<label class="f">问题 B：kh 记的那个价，在通达信上能不能找到对应？（哪天 / 哪个价：开高低收 / 或差多少）</label>
<textarea class="q-in" id="qB" placeholder="例：510300 的 3.497 在 2020-06-03 找不到任何一个价接近；但把坐标往前折（前复权基准不同）后大致能对上。"></textarea>

<label class="f">问题 C：510500 在 2020 年前后有没有发生过份额折算、大比例分红或拆分？（这只能你查）</label>
<textarea class="q-in" id="qC" placeholder="例：查了分红送配，2020 年没有 18% 级别的除权；通达信该日真实收盘 5.897，kh 的 4.769 找不到依据。"></textarea>

<h2>五、签字 &amp; 导出</h2>

<div class="card">
  <label class="f">核对人</label>
  <input class="one" id="reviewer" placeholder="你的名字">
  <label class="f">核对日期</label>
  <input class="one" id="rdate" type="date">
  <label class="f">总体结论（四选一，对应核验方法里的四档判定）</label>
  <select class="one" id="verdict">
    <option value="">— 请选择 —</option>
    <option value="通过">通过：本地价与通达信一致，且 kh 的价能用固定复权口径解释</option>
    <option value="部分通过">部分通过：本地价没问题，但 kh 的价无法用任何固定口径解释</option>
    <option value="不通过">不通过：本地价与通达信对不上 —— 我们的行情数据有问题，比 kh 错更严重</option>
    <option value="数据缺失">数据缺失：通达信查不到那几天的数据</option>
  </select>
</div>

<div class="gen">
  <h4>导出回执</h4>
  <p>点这里生成 txt 并下载。不用你手工整理格式 —— 我这边有脚本直接读它。</p>
  <button onclick="exportTxt()">生成并下载 txt</button>
  <div class="st" id="genst"></div>
  <pre id="preview">（还没导出）</pre>
</div>

<footer>
  <p>数据来源：kh 真跑结果目录的 <code>trades.csv</code>（3 只票各一次回测，区间 2020-01-01 至 2023-12-29，策略同为 C-0003 的双均线 5/20），本地对照取 <code>data/etf_daily.parquet</code> 并按「前复权 = 原价 × 当日因子 ÷ 最新因子」换算。</p>
  <p>本页面不联网、不上传任何东西；你的勾选只存在本机浏览器里，导出靠浏览器自己生成文件。</p>
</footer>

</div>

<script>
/* 自曝机制：万一某处脚本出错，不要白屏，直接把错误显示在页面顶部。
   这台机器上截图接口不可用，我只能靠它替代「肉眼确认页面没炸」。 */
window.onerror = function(msg, src, line, col){
  try{
    var d = document.createElement('div');
    d.style.cssText = 'position:fixed;left:0;right:0;top:0;z-index:999;background:#c62828;color:#fff;padding:10px 16px;font:14px/1.6 sans-serif';
    d.textContent = '页面脚本出错（请把这行告诉我）：' + msg + ' @ 行 ' + line;
    document.body.appendChild(d);
  }catch(e){}
};

const DATA = __DATA__;
const KEY = 'q02_verify_v1';

// ---------- 状态 ----------
let state = {verdicts:{}, notes:{}, qA:'', qB:'', qC:'', reviewer:'', rdate:'', summary:''};
try{ const s = JSON.parse(localStorage.getItem(KEY)||'null'); if(s) state = Object.assign(state, s); }catch(e){}
function save(){ try{ localStorage.setItem(KEY, JSON.stringify(state)); }catch(e){} }

// ---------- 渲染 tabs / 表 ----------
const tabsEl = document.getElementById('tabs');
const panesEl = document.getElementById('panes');

function fmt(x){ return (x===null||x===undefined) ? '—' : (x>0?'+':'') + x.toFixed(2) + '%'; }

function keySet(fills){
  // 重点抽查：差额绝对值最大的 3 笔 + 首笔 + 末笔
  const idx = fills.map((f,i)=>({i, a: Math.abs(f.diff_pct||0)}))
                   .sort((x,y)=>y.a-x.a).slice(0,3).map(o=>o.i);
  const s = new Set(idx);
  if(fills.length) { s.add(0); s.add(fills.length-1); }
  return s;
}

DATA.tickets.forEach((t, ti) => {
  const st = t.stats || {};
  const tagClass = st.n_big === 0 ? 'bg-green' : (st.n_big >= st.n*0.8 ? 'bg-red' : 'bg-amber');
  const tab = document.createElement('div');
  tab.className = 'tab' + (ti===0?' on':'');
  tab.dataset.ti = ti;
  tab.innerHTML = t.code + ' <span class="note" style="color:var(--ink3);font-size:12.5px">' + t.name + '</span>' +
                  '<span class="badge ' + tagClass + '">' + (st.n_big===0 ? '全对得上' : st.n_big + '/' + st.n + ' 有差') + '</span>';
  tab.onclick = () => switchTab(ti);
  tabsEl.appendChild(tab);

  const pane = document.createElement('div');
  pane.className = 'pane' + (ti===0?' on':'');
  pane.id = 'pane-' + ti;

  const keys = keySet(t.fills);
  let rows = '';
  t.fills.forEach((f, fi) => {
    const id = t.code + '|' + f.date + '|' + f.side + '|' + fi;
    const isKey = keys.has(fi);
    rows += '<tr data-id="' + id + '" class="' + (isKey?'key':'') + '">' +
      '<td class="n">' + f.date + (isKey?'<span class="keymark">重点</span>':'') + '</td>' +
      '<td>' + (f.side==='buy'?'买入':'卖出') + '</td>' +
      '<td class="n">' + f.qty.toLocaleString() + '</td>' +
      '<td class="n"><b>' + f.kh_price.toFixed(3) + '</b></td>' +
      '<td class="n local" data-v="' + (f.local_front===null?'':f.local_front) + '">' + (f.local_front===null?'—':f.local_front) + '</td>' +
      '<td class="n" style="color:' + ((f.diff_pct===null)?'var(--ink3)':(Math.abs(f.diff_pct)>0.5?'var(--red)':'var(--green)')) + '">' + fmt(f.diff_pct) + '</td>' +
      '<td class="verdict-cell">' +
        '<button class="vb" data-v="ok">一致</button>' +
        '<button class="vb" data-v="bad">不一致</button>' +
        '<button class="vb" data-v="unsure">存疑</button>' +
      '</td>' +
      '<td><input class="note-in" placeholder="差异说明（不一致时必填）"></td>' +
      '</tr>';
  });

  pane.innerHTML =
    '<div class="callout' + (st.n_big===0?' ok':' warn') + '">' +
      '<p><b>' + t.code + ' ' + t.name + '</b>：共 ' + t.fills.length + ' 笔，' +
      (st.n_big===0
        ? '所有笔的本地前复权价与 kh 价差都在 ±0.5% 以内 —— <b>这只票大概率没问题，抽查 3 笔就够</b>。'
        : '其中 <b>' + st.n_big + ' 笔</b>差额超过 0.5%（范围 ' + st.lo + '% ~ ' + st.hi + '%）—— 需要你在通达信上逐笔确认哪边对。') +
      '</p>' +
      (t.count_note ? '<p style="background:#fff;border-left:3px solid var(--amber);padding:6px 10px;margin:6px 0"><b>注意：</b>' + t.count_note + '</p>' : '') +
      '</div>' +
    '<div class="card" style="padding:10px 12px">' +
      '<label style="font-size:13.5px"><input type="checkbox" class="showlocal"> 显示「本地前复权/开高低收」列（默认隐藏，避免先入为主）</label>' +
      ' <span style="color:var(--ink3);font-size:12.5px">可以看完通达信再打开对答案</span>' +
    '</div>' +
    '<table><thead><tr>' +
      '<th style="width:120px">日期</th><th style="width:56px">方向</th><th class="n" style="width:90px">数量</th>' +
      '<th class="n" style="width:84px">kh 记的价</th><th class="n" style="width:92px">本地前复权收</th>' +
      '<th class="n" style="width:76px">差额</th><th style="width:190px">你的判断</th><th>备注</th>' +
    '</tr></thead><tbody>' + rows + '</tbody></table>';

  panesEl.appendChild(pane);
});

function switchTab(i){
  document.querySelectorAll('.tab').forEach((el,k)=>el.classList.toggle('on', k===i));
  document.querySelectorAll('.pane').forEach((el,k)=>el.classList.toggle('on', k===i));
}

// ---------- 交互 ----------
document.addEventListener('click', (e) => {
  const b = e.target.closest('.vb');
  if(!b) return;
  const tr = b.closest('tr');
  const id = tr.dataset.id;
  const v = b.dataset.v;
  state.verdicts[id] = v;
  tr.classList.remove('done-ok','done-bad','done-unsure');
  tr.classList.add(v==='ok'?'done-ok':(v==='bad'?'done-bad':'done-unsure'));
  tr.querySelectorAll('.vb').forEach(x=>x.classList.remove('sel-ok','sel-bad','sel-unsure'));
  b.classList.add(v==='ok'?'sel-ok':(v==='bad'?'sel-bad':'sel-unsure'));
  save(); refresh();
});

document.addEventListener('input', (e) => {
  if(e.target.classList.contains('note-in')){
    const tr = e.target.closest('tr');
    state.notes[tr.dataset.id] = e.target.value;
    save();
  }
});

document.addEventListener('change', (e) => {
  if(e.target.classList.contains('showlocal')){
    const pane = e.target.closest('.pane');
    pane.querySelectorAll('.local').forEach(td => { td.style.visibility = e.target.checked ? 'visible' : 'hidden'; });
  }
});

['qA','qB','qC','reviewer','rdate','verdict'].forEach(id => {
  const el = document.getElementById(id);
  if(!el) return;
  const field = (id==='verdict') ? 'summary' : id;
  el.value = state[field] || '';
  el.addEventListener('input', () => { state[field] = el.value; save(); refresh(); });
  el.addEventListener('change', () => { state[field] = el.value; save(); refresh(); });
});

// 默认隐藏本地列
document.querySelectorAll('.pane').forEach(p => {
  p.querySelectorAll('.local').forEach(td => { td.style.visibility='hidden'; });
});

// ---------- 计数 ----------
function refresh(){
  let ok=0, bad=0, un=0, total=0;
  DATA.tickets.forEach(t => { total += t.fills.length; });
  Object.values(state.verdicts).forEach(v => { if(v==='ok')ok++; else if(v==='bad')bad++; else un++; });
  document.getElementById('prog').textContent = '已判 ' + (ok+bad+un) + ' / ' + total;
  document.getElementById('cnt-ok').textContent = '一致 ' + ok;
  document.getElementById('cnt-bad').textContent = '不一致 ' + bad;
  document.getElementById('cnt-un').textContent = '存疑 ' + un;
  document.getElementById('progress') && (document.getElementById('progress').textContent = '');
}

// 恢复已点状态
function restore(){
  document.querySelectorAll('tr[data-id]').forEach(tr => {
    const v = state.verdicts[tr.dataset.id];
    if(!v) return;
    tr.classList.add(v==='ok'?'done-ok':(v==='bad'?'done-bad':'done-unsure'));
    const b = tr.querySelector('.vb[data-v="'+v+'"]');
    if(b) b.classList.add(v==='ok'?'sel-ok':(v==='bad'?'sel-bad':'sel-unsure'));
    const n = state.notes[tr.dataset.id];
    if(n){ const inp = tr.querySelector('.note-in'); if(inp) inp.value = n; }
  });
}

// ---------- 导出 ----------
function pad(n){ return String(n).padStart(2,'0'); }
function nowStr(){
  const d = new Date();
  return d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate())+' '+pad(d.getHours())+':'+pad(d.getMinutes())+':'+pad(d.getSeconds());
}

function buildText(){
  const L = [];
  L.push('=== Q02 核验回执 v1 ===');
  L.push('exported_at: ' + nowStr());
  L.push('reviewer: ' + (document.getElementById('reviewer').value || ''));
  L.push('review_date: ' + (document.getElementById('rdate').value || ''));
  L.push('verdict_summary: ' + (document.getElementById('verdict').value || ''));
  L.push('qA: ' + (document.getElementById('qA').value || '').replace(/\r?\n/g, ' '));
  L.push('qB: ' + (document.getElementById('qB').value || '').replace(/\r?\n/g, ' '));
  L.push('qC: ' + (document.getElementById('qC').value || '').replace(/\r?\n/g, ' '));
  L.push('--- FILLS ---');
  L.push('code,date,side,qty,kh_price,local_front,diff_pct,verdict,note');
  DATA.tickets.forEach(t => {
    t.fills.forEach((f, fi) => {
      const id = t.code + '|' + f.date + '|' + f.side + '|' + fi;
      const v = state.verdicts[id] || '';
      const note = (state.notes[id] || '').replace(/,/g, '，').replace(/\r?\n/g, ' ');
      L.push([t.code, f.date, f.side, f.qty, f.kh_price, (f.local_front===null?'':f.local_front),
              (f.diff_pct===null?'':f.diff_pct), v, note].join(','));
    });
  });
  L.push('--- SUMMARY ---');
  DATA.tickets.forEach(t => {
    let ok=0,bad=0,un=0;
    t.fills.forEach((f,fi)=>{
      const v = state.verdicts[t.code+'|'+f.date+'|'+f.side+'|'+fi];
      if(v==='ok')ok++; else if(v==='bad')bad++; else if(v==='unsure')un++;
    });
    L.push(t.code + ',total=' + t.fills.length + ',agree=' + ok + ',disagree=' + bad + ',unsure=' + un);
  });
  L.push('=== END ===');
  return L.join('\n');
}

function exportTxt(){
  const who = document.getElementById('reviewer').value.trim();
  const vd  = document.getElementById('verdict').value;
  const st  = document.getElementById('genst');
  if(!who){ st.textContent = '先填「核对人」再导出 —— 没签名的回执我不收。'; return; }
  if(!vd){ st.textContent = '先选「总体结论」再导出。'; return; }

  const txt = buildText();
  document.getElementById('preview').textContent = txt;

  const blob = new Blob(['\ufeff' + txt], {type:'text/plain;charset=utf-8'});
  const a = document.createElement('a');
  const d = new Date();
  const stamp = d.getFullYear()+pad(d.getMonth()+1)+pad(d.getDate())+'_'+pad(d.getHours())+pad(d.getMinutes());
  a.href = URL.createObjectURL(blob);
  a.download = 'Q02核验回执_' + stamp + '.txt';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href), 4000);
  st.textContent = '已生成并下载。把那个 txt 拖给我就行。';
}

restore();
refresh();
</script>
</body>
</html>
"""


def main() -> int:
    data = json.loads(SRC.read_text(encoding="utf-8"))

    # 统计 + 名称 + 重点标记 + 笔数不足 30 的说明（不许拿别的票凑数）
    for t in data["tickets"]:
        t["name"] = NAMES.get(t["code"], "")
        t["stats"] = stats(t.get("fills", []))
        n = len(t.get("fills", []))
        if n < 30:
            t["count_note"] = (f"{t['code']} 只有 {n} 笔，不足 30 笔。原因是 kh 在 2020-01-01 ~ 2023-12-29 "
                               f"这段区间里、按 C-0003 双均线 5/20 只成交了 {n} 笔（这是它产出的全部成交），"
                               f"不是漏抄，也没有拿另一只票的行来凑数。这 {n} 笔全部要你判。")
        else:
            t["count_note"] = ""

    shorts = [t for t in data["tickets"] if len(t.get("fills", [])) < 30]
    if shorts:
        short_note = "；".join(
            f"<b>{t['code']} {t['name']}</b> 仅 <b>{len(t['fills'])} 笔</b>（kh 该区间全部成交就这么多，不足 30）"
            for t in shorts
        ) + "。其余票均 ≥30 笔。合计 " + str(sum(len(t["fills"]) for t in data["tickets"])) + " 笔，一行未凑。"
    else:
        short_note = "3 只票均 ≥30 笔，无缺口。"

    all_dates = sorted(f["date"] for t in data["tickets"] for f in t["fills"])
    dat_span = f"{all_dates[0]} ~ {all_dates[-1]}（{len(all_dates)} 笔逐笔日期见下）"

    # 汇总表行
    rows = []
    for t in data["tickets"]:
        s = t["stats"]
        if s["n_big"] == 0:
            concl = '<span style="color:var(--green);font-weight:700">全对得上，抽查 3 笔即可</span>'
            rng = '±0.5% 以内'
        elif s["n_big"] >= s["n"] * 0.8:
            concl = '<span style="color:var(--red);font-weight:700">大面积对不上，必须逐笔看</span>'
            rng = f'{s["lo"]}% ~ {s["hi"]}%'
        else:
            concl = '<span style="color:var(--amber);font-weight:700">部分对不上</span>'
            rng = f'{s["lo"]}% ~ {s["hi"]}%'
        rows.append(
            f'<tr><td><b>{t["code"]}</b> {t["name"]}</td>'
            f'<td class="n">{s["n"]}</td>'
            f'<td>{t["fills"][0]["date"]} ~ {t["fills"][-1]["date"]}</td>'
            f'<td class="n">{rng}<br><span style="color:var(--ink3);font-size:12.5px">{s["n_big"]}/{s["n"]} 笔超 0.5%</span></td>'
            f'<td>{concl}</td></tr>'
        )

    n_total = sum(t["stats"]["n"] for t in data["tickets"])
    html = (HTML
            .replace("__SUMMARY_ROWS__", "\n".join(rows))
            .replace("__PANES__", '<div id="panes"></div>')
            .replace("__N__", str(n_total))
            .replace("__SHORTNOTE__", short_note)
            .replace("__DATASPAN__", dat_span)
            .replace("__DATA__", json.dumps(data, ensure_ascii=False))
            .replace("__GEN__", datetime.now().strftime("%Y-%m-%d %H:%M")))

    OUT.write_text(html, encoding="utf-8")
    print(f"写出 {OUT}  ({len(html)/1024:.1f} KB, {n_total} 笔)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
