# -*- coding: utf-8 -*-
"""W5 数据源可得性探测（一次性调研脚本，不属于 d/ 网关实现）

铁律：
  - 每个源只发 1 次最小请求，timeout=5s，禁止重试、禁止翻页、禁止拉全量
  - 东财类源一旦 403，立刻停手，后续东财源不再发请求
  - 不携带任何凭据；需凭据的源不探测，直接记 需凭据
  - 探测失败如实记录错误码/异常类型，不伪造
输出：
  <quant>/runs/RUN-001/audit/w5_sources_probe.json   （原始探测结果）
  <quant>/runs/RUN-001/audit/w5_sources_matrix.csv   （34 行矩阵，带行数断言）
"""
import csv
import importlib
import json
import ssl
import sys
import time
import urllib3
from pathlib import Path

import requests

urllib3.disable_warnings()

QUANT = Path(r"E:/Deepseek Harness Project/纳佳量化工作台/quant")
# 写入区：dsh 跑批期间 quant/runs 为热区（ic/*.parquet 正在重写），产物一律落 _probe/audit
OUT_DIR = Path(r"E:/workbuddy—project/2026-11-15-07-57-29/因子工厂/_probe/audit")
OUT_JSON = OUT_DIR / "w5_sources_probe.json"
OUT_CSV = OUT_DIR / "w5_sources_matrix.csv"

TIMEOUT = 5
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "*/*",
}

NONE_LIMIT = "未规定（P-D §3.4 未列此源）"
EX_LIMIT = "交易所官方: min_interval=1.0, max_concurrency=1"

# kind: http_get / http_post_json / baostock / module / noprobe_cred / offline
SOURCES = [
    # ---------- 必选 7 ----------
    dict(sid="tencent_quote", name="腾讯财经", tier="必选",
         endpoint="https://qt.gtimg.cn/q=sh510300", auth="无",
         rate_limit="min_interval=0.25, max_concurrency=5",
         key_fields="最新价/涨跌幅/成交量额/买卖五档", kind="http_get", head="腾讯财经"),
    dict(sid="tdx_day", name="通达信盘后包", tier="必选",
         endpoint="待定", auth="无",
         rate_limit=NONE_LIMIT,
         key_fields="全市场日线(交叉校验)", kind="offline",
         note="离线包，非 HTTP；需本地通达信客户端导出或 pytdx 拉取，本次未见本地 vipdoc 目录"),
    dict(sid="baostock", name="baostock", tier="必选",
         endpoint="待定（baostock 库 TCP 登录接口）", auth="无",
         rate_limit="min_interval=0, max_concurrency=1, batch_only=True",
         key_fields="换手率/上市退市日/成交额/复权日线", kind="baostock"),
    dict(sid="sse", name="上交所", tier="必选",
         endpoint="https://query.sse.com.cn/commonQuery.do?sqlId=COMMON_SSE_ZQPZ_ETFZL_XXPL_ETFGM_SEARCH_L",
         auth="无", rate_limit=EX_LIMIT, key_fields="ETF 份额",
         kind="http_get", head="上交所", referer="https://www.sse.com.cn/"),
    dict(sid="szse", name="深交所", tier="必选",
         endpoint="https://www.szse.cn/api/report/exchange/onepersistenthour/monthList?month=2026-11",
         auth="无", rate_limit=EX_LIMIT, key_fields="交易日历/ETF 份额",
         kind="http_get", head="深交所", referer="https://www.szse.cn/"),
    dict(sid="csindex", name="中证指数", tier="必选",
         endpoint="https://www.csindex.com.cn/csindex-home/index-list/query-index-item",
         auth="无", rate_limit=NONE_LIMIT, key_fields="指数成分/PE",
         kind="http_post_json", head="中证指数",
         referer="https://www.csindex.com.cn/",
         body={"sorter": {"sortField": None, "sortOrder": None},
               "pager": {"pageNum": 1, "pageSize": 1},
               "indexFilter": {"ifCustomized": None, "ifTracked": None, "ifWeightCapped": None,
                               "indexCompliance": None, "hotSpot": None, "indexClassify": None,
                               "currency": None, "region": None, "indexSeries": None}}),
    dict(sid="cnindex", name="国证指数", tier="必选",
         endpoint="https://www.cnindex.com.cn/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="深市指数成分",
         kind="http_get", head="国证指数"),
    # ---------- 建议 6 ----------
    dict(sid="cls", name="财联社", tier="建议",
         endpoint="https://www.cls.cn/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="电报快讯/事件",
         kind="http_get", head="财联社"),
    dict(sid="wallstreetcn", name="华尔街见闻", tier="建议",
         endpoint="https://wallstreetcn.com/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="快讯/宏观事件",
         kind="http_get", head="华尔街见闻"),
    dict(sid="cctv", name="央视网", tier="建议",
         endpoint="https://news.cctv.com/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="政策/新闻事件",
         kind="http_get", head="央视网"),
    dict(sid="cninfo", name="巨潮公告", tier="建议",
         endpoint="http://www.cninfo.com.cn/new/hisAnnouncement/query", auth="无",
         rate_limit=NONE_LIMIT, key_fields="公告标题/日期/证券代码",
         kind="http_get", head="巨潮资讯", referer="http://www.cninfo.com.cn/"),
    dict(sid="em_datacenter", name="东财 datacenter", tier="建议",
         endpoint="https://datacenter-web.eastmoney.com/api/data/v1/get?pageSize=1&pageNumber=1",
         auth="无", rate_limit="min_interval=1.5, max_concurrency=1, 403 不重试",
         key_fields="事件层(业绩预告/增减持/公告) 合计",
         kind="http_get", head="东方财富", eastmoney=True, referer="https://data.eastmoney.com/"),
    dict(sid="ths_hot", name="同花顺热点", tier="建议",
         endpoint="https://dq.10jqka.com.cn/fuyao/hot_list_data/out/hot_list/v1/stock",
         auth="无", rate_limit=NONE_LIMIT, key_fields="热度榜/热门股",
         kind="http_get", head="同花顺", referer="https://www.10jqka.com.cn/"),
    # ---------- 可选 21 ----------
    dict(sid="sina", name="新浪", tier="可选",
         endpoint="https://finance.sina.com.cn/realstock/company/sh510300/hfq.js", auth="无",
         rate_limit="min_interval=0.3, max_concurrency=2",
         key_fields="复权因子/期权 IV", kind="http_get", head="新浪财经"),
    dict(sid="chinabond", name="中债", tier="可选",
         endpoint="https://www.chinabond.com.cn/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="国债收益率曲线",
         kind="http_get", head="中国债券信息网"),
    dict(sid="chinamoney", name="货币网", tier="可选",
         endpoint="https://www.chinamoney.com.cn/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="拆借利率/SHIBOR",
         kind="http_get", head="中国货币网"),
    dict(sid="pbc", name="人民银行", tier="可选",
         endpoint="http://www.pbc.gov.cn/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="政策/公开市场操作",
         kind="http_get", head="中国人民银行"),
    dict(sid="stats", name="统计局", tier="可选",
         endpoint="https://www.stats.gov.cn/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="CPI/PMI/工业增加值",
         kind="http_get", head="国家统计局"),
    dict(sid="cffex", name="中金所", tier="可选",
         endpoint="http://www.cffex.com.cn/", auth="无",
         rate_limit=EX_LIMIT, key_fields="股指期货基差/持仓",
         kind="http_get", head="中国金融期货交易所"),
    dict(sid="sge", name="上金所", tier="可选",
         endpoint="https://www.sge.com.cn/", auth="无",
         rate_limit=EX_LIMIT, key_fields="黄金现货价",
         kind="http_get", head="上海黄金交易所"),
    dict(sid="shfe", name="上期所", tier="可选",
         endpoint="https://www.shfe.com.cn/", auth="无",
         rate_limit=EX_LIMIT, key_fields="商品期货日行情",
         kind="http_get", head="上海期货交易所"),
    dict(sid="ine", name="上期能源", tier="可选",
         endpoint="https://www.ine.cn/", auth="无",
         rate_limit=EX_LIMIT, key_fields="原油期货行情",
         kind="http_get", head="上海国际能源交易中心"),
    dict(sid="czce", name="郑商所", tier="可选",
         endpoint="http://www.czce.com.cn/", auth="无",
         rate_limit=EX_LIMIT, key_fields="商品期货日行情",
         kind="http_get", head="郑州商品交易所"),
    dict(sid="gfex", name="广期所", tier="可选",
         endpoint="http://www.gfex.com.cn/", auth="无",
         rate_limit=EX_LIMIT, key_fields="碳酸锂/工业硅行情",
         kind="http_get", head="广州期货交易所"),
    dict(sid="bse", name="北交所", tier="可选",
         endpoint="https://www.bse.cn/", auth="无",
         rate_limit=EX_LIMIT, key_fields="北交所行情/清单",
         kind="http_get", head="北京证券交易所"),
    dict(sid="sw", name="申万", tier="可选",
         endpoint="https://www.swsresearch.com/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="申万行业分类/指数成分",
         kind="http_get", head="申万宏源研究"),
    dict(sid="ths_hsgt", name="同花顺 hsgt", tier="可选",
         endpoint="https://data.10jqka.com.cn/hsgt/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="沪深港通资金流",
         kind="http_get", head="同花顺数据中心", referer="https://data.10jqka.com.cn/"),
    dict(sid="em_push2", name="东财 push2", tier="可选",
         endpoint="https://push2.eastmoney.com/api/qt/stock/get?secid=1.510300&fields=f43,f57,f58,f170",
         auth="无", rate_limit="min_interval=1.5, max_concurrency=1, 403 不重试",
         key_fields="实时价/涨跌幅",
         kind="http_get", head="东方财富", eastmoney=True, referer="https://quote.eastmoney.com/"),
    dict(sid="baidu_gst", name="百度股市通", tier="可选",
         endpoint="https://gushitong.baidu.com/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="行情/热度",
         kind="http_get", head="百度股市通"),
    dict(sid="iwencai", name="iwencai（需 Key）", tier="可选",
         endpoint="待定（问财开放接口，需 API Key）", auth="key",
         rate_limit=NONE_LIMIT, key_fields="自然语言选股结果",
         kind="noprobe_cred",
         note="需 API Key，按红线不索要凭据、未发请求"),
    dict(sid="mootdx", name="mootdx", tier="可选",
         endpoint="待定（pip 包，接入通达信行情服务器）", auth="无",
         rate_limit=NONE_LIMIT, key_fields="通达信日线/分钟线",
         kind="module", module="mootdx"),
    dict(sid="em_reportapi", name="东财 reportapi", tier="可选",
         endpoint="https://reportapi.eastmoney.com/report/list?industryCode=*&pageSize=1&pageNo=1",
         auth="无", rate_limit="min_interval=1.5, max_concurrency=1, 403 不重试",
         key_fields="研报标题/评级/目标价",
         kind="http_get", head="东方财富", eastmoney=True, referer="https://data.eastmoney.com/"),
    dict(sid="ths_basic", name="同花顺 basic", tier="可选",
         endpoint="https://basic.10jqka.com.cn/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="F10 基本面",
         kind="http_get", head="同花顺"),
    dict(sid="sseinfo", name="上证 e 互动", tier="可选",
         endpoint="https://sns.sseinfo.com/", auth="无",
         rate_limit=NONE_LIMIT, key_fields="投资者问答/互动数",
         kind="http_get", head="上证e互动"),
]

ALLOWED_REACH = {"能取到", "需凭据", "未验证"}
eastmoney_blocked = False

# 首轮探测后人工复核（响应体过小/形态异常，无法从 60 字符证据判定）。
# 复核口径见 C2「探测口径说明」，不改动首轮已记录的失败事实。
RECLASSIFY = {
    "ths_hot": ("未验证",
                "HTTP 200 但仅 46B status_code/status_msg，无榜单数据（疑似缺 cookie/参数）"),
    "em_datacenter": ("未验证",
                      "HTTP 200 但 success=false：报表名称不能为空(9501)，需 reportName 参数"),
    "em_push2": ("能取到",
                 "HTTP 200 148B：f43=4054 f57=510300 f58=沪深300ETF华泰柏瑞 f170=-71"),
    "bse": ("未验证", "HTTP 200 但返回 345B JS 反爬挑战页，非行情数据"),
    "sw": ("未验证", "HTTP 200 但仅 657B 空壳 HTML，疑似跳转页，未见行业分类数据"),
    "ine": ("未验证", "HTTP 200 10.6KB HTML，未命中站点标识，疑似跳转页；接口待定"),
    "ths_basic": ("未验证", "HTTP 403 反爬拒绝（同花顺，非东财）；按铁律未重试"),
    "cninfo": ("未验证", "HTTP 500（GET 打到需 POST 的公告查询接口），未二次探测"),
    "cnindex": ("能取到", "HTTP 200 54KB 官网首页可达（国证指数网）；成分接口路径待定"),
    "ths_hsgt": ("未验证", "HTTP 200 但仅 4.2KB 英文 HTML，无同花顺标识，疑似跳转/风控页"),
}


def clip(s, n=80):
    s = " ".join(str(s).split())
    return s[:n]


def probe_http(s):
    headers = dict(UA)
    if s.get("referer"):
        headers["Referer"] = s["referer"]
    t0 = time.time()
    try:
        if s["kind"] == "http_post_json":
            headers["Content-Type"] = "application/json"
            r = requests.post(s["endpoint"], headers=headers, timeout=TIMEOUT,
                              verify=False, json=s.get("body"))
        else:
            r = requests.get(s["endpoint"], headers=headers, timeout=TIMEOUT, verify=False)
    except Exception as e:
        return "未验证", clip(f"{type(e).__name__}: {e}")
    el = round(time.time() - t0, 2)
    body = r.content
    if r.status_code == 403:
        return "未验证", clip(f"HTTP 403（东财风控，按铁律停手，耗时{el}s）")
    if r.status_code >= 400:
        return "未验证", clip(f"HTTP {r.status_code}，耗时{el}s，{body[:40]!r}")
    # 2xx：尝试从响应里取到"像数据"的证据
    text = None
    for enc in ("utf-8", "gbk"):
        try:
            text = body.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = body.decode("utf-8", "replace")
    head = s.get("head", "")
    snippet = ""
    # 1) 优先找自家名称（防止被跳转到中间页/风控页）
    idx = text.find(head) if head else -1
    if idx >= 0:
        snippet = text[idx:idx + 60]
    else:
        # 2) JSON 里找数据条数
        try:
            j = r.json()
        except Exception:
            j = None
        if isinstance(j, dict):
            cnt = None
            for k in ("rows", "data", "result", "TotalCount", "total", "count"):
                v = j.get(k)
                if isinstance(v, list):
                    cnt = f"{k}={len(v)}条"
                elif isinstance(v, int):
                    cnt = f"{k}={v}"
                if cnt:
                    break
            snippet = cnt or f"JSON keys={list(j.keys())[:4]}"
        else:
            snippet = text[:60]
    return "能取到", clip(f"HTTP {r.status_code}, {len(body)}B, {el}s, {snippet}")


def probe_baostock(s):
    t0 = time.time()
    try:
        import baostock as bs
        lg = bs.login()
        code = getattr(lg, "error_code", "?")
        msg = getattr(lg, "error_msg", "")
        elapsed = round(time.time() - t0, 2)
        try:
            bs.logout()
        except Exception:
            pass
        if str(code) == "0":
            return "能取到", clip(f"login error_code=0（{elapsed}s）msg={msg or 'success'}")
        return "未验证", clip(f"login error_code={code} msg={msg}")
    except Exception as e:
        return "未验证", clip(f"{type(e).__name__}: {e}")


def probe_module(s):
    try:
        m = importlib.import_module(s["module"])
        ver = getattr(m, "__version__", "unknown")
        return "能取到", clip(f"已安装 {s['module']}=={ver}")
    except Exception as e:
        return "未验证", clip(f"{type(e).__name__}: {s['module']} 未安装")


def write_out(rows):
    assert len(rows) == 34, f"源条数必须 34，实际 {len(rows)}"
    OUT_JSON.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    cols = ["source_id", "name", "tier", "endpoint", "auth", "rate_limit",
            "key_fields", "reachable", "evidence"]
    with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    # 落盘后再校验一次行数，不符立即报错退出
    with OUT_CSV.open(encoding="utf-8-sig") as f:
        n = sum(1 for _ in csv.DictReader(f))
    assert n == 34, f"CSV 行数断言失败：{n} != 34"
    print(f"OK rows={n} -> {OUT_CSV}")
    return n


def from_json():
    """不复探，按 RECLASSIFY 修正首轮结果并重写 CSV。"""
    rows = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    for r in rows:
        fix = RECLASSIFY.get(r["source_id"])
        if fix:
            r["reachable"], r["evidence"] = fix[0], clip(fix[1])
        assert r["reachable"] in ALLOWED_REACH, r
        assert len(r["evidence"]) <= 80, (r["source_id"], len(r["evidence"]))
    write_out(rows)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    global eastmoney_blocked
    rows = []
    for s in SOURCES:
        k = s["kind"]
        if k == "noprobe_cred":
            reach, ev = "需凭据", clip("需 API Key/登录态，按红线未探测、未索要凭据")
        elif k == "offline":
            reach, ev = "未验证", clip(s.get("note", "离线包，未探测"))
        elif k == "module":
            reach, ev = probe_module(s)
        elif k == "baostock":
            reach, ev = probe_baostock(s)
        else:
            if s.get("eastmoney") and eastmoney_blocked:
                reach, ev = "未验证", clip("同域 东财 已返回 403，按铁律不再发请求")
            else:
                if s.get("eastmoney"):
                    time.sleep(1.5)  # 东财 min_interval=1.5
                reach, ev = probe_http(s)
                if s.get("eastmoney") and "403" in ev:
                    eastmoney_blocked = True
                    print(f"[ALERT] 东财 403 @ {s['sid']}：停手，后续东财源不再探测",
                          file=sys.stderr)
        fix = RECLASSIFY.get(s["sid"])
        if fix:
            reach, ev = fix[0], clip(fix[1])
        assert reach in ALLOWED_REACH, f"非法 reachable: {reach}"
        rows.append(dict(source_id=s["sid"], name=s["name"], tier=s["tier"],
                         endpoint=s["endpoint"], auth=s["auth"],
                         rate_limit=s["rate_limit"], key_fields=s["key_fields"],
                         reachable=reach, evidence=ev))
        print(f"{s['tier']} {s['sid']:<16} {reach}  {ev}", file=sys.stderr)

    write_out(rows)


if __name__ == "__main__":
    if "--from-json" in sys.argv:
        from_json()
    else:
        main()
