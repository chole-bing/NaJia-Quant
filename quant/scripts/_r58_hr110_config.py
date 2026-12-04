import sys, json
sys.path.insert(0, r"E:\Deepseek Harness Project\纳佳量化工作台\quant")
from d.gate import load_config
cfg = load_config()
s = json.dumps(cfg, default=str, ensure_ascii=False)
print("max_symbol_pos 出现:", "max_symbol_pos" in s)
print("holdings_n 出现:", "holdings_n" in s)
assert "max_symbol_pos" in s and "holdings_n" in s
print("OK")
