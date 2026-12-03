# coding: utf-8
"""C 侧方法论库的只读 loader（HR-71 / NF71）。

为什么要有这一层
----------------
出包线过去把"策略怎么生成"写在 build.py 的分支里，方法论只活在人的脑子里：
换个人接手，既不知道有几种打法，也不知道每种打法的必答问题。这里把方法论
变成**数据**：每个 yaml 一种打法，loader 只负责「发现 + 校验 + 列出」，不改
任何文件、不参与出包决策。

关键约束（反例就打在这上面）
--------------------------
· 目录扫描是 glob，不是硬编码文件名清单 —— 往目录里丢一个 test_method.yaml，
  loader 必须自动多列出一种；写死清单会让这个反例静默通过。
· 字段校验是逐字段查，缺一个就报红且退出码非 0 —— 不是"尽量读"。
· 模板里的 {{slot}} 占位符必须都能在「参数槽位」里找到，防止模板引用幽灵参数。

用法
----
  python -m c.methods_loader                 # 列出全部 + 校验，全绿 exit=0
  python -m c.methods_loader --list          # 只列 id / 名称
  python -m c.methods_loader --dir <path>    # 指向另一个目录（反例测试用）
  python -m c.methods_loader --check         # 只校验，不列详情
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

METHODS_DIR = Path(__file__).resolve().parent / "methods"

#: 每种方法论必须齐全的 7 个字段（顺序即报告顺序）。
REQUIRED_FIELDS = (
    "id", "名称", "适用盘感", "必答问题", "参数槽位", "生成模板", "依据",
)
SLOT_FIELDS = ("key", "含义", "取值", "默认")
_PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")


def iter_yaml_files(directory: str | Path | None = None) -> list[Path]:
    """发现所有 yaml。只认 *.yaml（不认 .yml，避免两份源），按文件名排序。"""
    root = Path(directory) if directory is not None else METHODS_DIR
    if not root.is_dir():
        raise NotADirectoryError(f"方法论目录不存在：{root}")
    return sorted(root.glob("*.yaml"), key=lambda p: p.name)


def load_method(path: str | Path) -> dict:
    """读单个 yaml。utf-8-sig 兼容带 BOM 的文件；空文件返回 {} 交由校验报红。"""
    p = Path(path)
    data = yaml.safe_load(p.read_text(encoding="utf-8-sig"))
    return data if isinstance(data, dict) else {}


def load_all(directory: str | Path | None = None) -> list[tuple[Path, dict]]:
    """(文件路径, 数据) 列表。新增一个 yaml 就自动多一项，无白名单。"""
    return [(p, load_method(p)) for p in iter_yaml_files(directory)]


def validate_one(path: Path, data: dict) -> list[str]:
    """逐字段校验单个方法论。返回错误列表，空列表=通过。"""
    errs: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in data:
            errs.append(f"缺字段 {field}")
        elif data[field] is None or (isinstance(data[field], str) and not data[field].strip()) \
                or (isinstance(data[field], (list, dict)) and not data[field]):
            errs.append(f"字段 {field} 为空")

    mid = str(data.get("id") or "")
    if mid and mid != path.stem:
        errs.append(f"id={mid!r} 与文件名 {path.stem!r} 不一致")

    qs = data.get("必答问题")
    if isinstance(qs, list) and qs:
        bad = [i for i, q in enumerate(qs) if not isinstance(q, str) or not q.strip()]
        if bad:
            errs.append(f"必答问题第 {bad} 项不是非空字符串")

    slots = data.get("参数槽位")
    slot_keys: set[str] = set()
    if isinstance(slots, list) and slots:
        for i, s in enumerate(slots):
            if not isinstance(s, dict):
                errs.append(f"参数槽位第 {i} 项不是映射")
                continue
            miss = [f for f in SLOT_FIELDS if f not in s or s[f] in (None, "")]
            if miss:
                errs.append(f"参数槽位[{i}] 缺/空字段 {miss}")
            key = str(s.get("key") or "")
            if key:
                if key in slot_keys:
                    errs.append(f"参数槽位 key 重复：{key}")
                slot_keys.add(key)
    elif slots is not None:
        errs.append("参数槽位必须是非空列表")

    tpl = str(data.get("生成模板") or "")
    used = set(_PLACEHOLDER.findall(tpl))
    ghost = sorted(used - slot_keys)
    if ghost:
        errs.append(f"生成模板引用了未登记的槽位：{ghost}")

    return errs


def validate_all(directory: str | Path | None = None) -> tuple[bool, list[tuple[str, bool, list[str]]]]:
    """全库校验。返回 (是否全绿, [(文件名, ok, errors), ...])。"""
    pairs = load_all(directory)
    ids: dict[str, str] = {}
    rows: list[tuple[str, bool, list[str]]] = []
    for path, data in pairs:
        errs = validate_one(path, data)
        mid = str(data.get("id") or "")
        if mid in ids:
            errs.append(f"id 重复：{mid}（已见于 {ids[mid]}）")
        elif mid:
            ids[mid] = path.name
        rows.append((path.name, not errs, errs))
    return all(ok for _, ok, _ in rows), rows


def _main() -> int:
    ap = argparse.ArgumentParser(description="C 侧方法论库只读 loader")
    ap.add_argument("--dir", default=None, help="方法论目录（默认 c/methods）")
    ap.add_argument("--list", action="store_true", help="只列 id / 名称")
    ap.add_argument("--check", action="store_true", help="只校验，不列详情")
    args = ap.parse_args()

    pairs = load_all(args.dir)
    print(f"方法论目录：{Path(args.dir) if args.dir else METHODS_DIR}")
    print(f"发现 {len(pairs)} 种方法论")
    for path, data in pairs:
        if args.list:
            print(f"  - {data.get('id', '<无id>')} | {data.get('名称', '<无名称>')} ({path.name})")

    if args.list and not args.check:
        return 0

    ok, rows = validate_all(args.dir)
    for name, row_ok, errs in rows:
        print(f"{'PASS' if row_ok else 'FAIL'} {name}" + ("  | " + "; ".join(errs) if errs else ""))
    print(f"\n{sum(1 for _, r, _ in rows if r)}/{len(rows)} 校验通过")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(_main())
