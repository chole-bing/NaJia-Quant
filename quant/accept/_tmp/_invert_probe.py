import sys
sys.path.insert(0, r'E:\Deepseek Harness Project\纳佳量化工作台\quant')
from d.gate import load_config, ConfigError
try:
    load_config(r'E:\Deepseek Harness Project\纳佳量化工作台\quant\accept\_tmp\inverted_levels.yaml')
except ConfigError as e:
    print('REJECTED:', e)
    sys.exit(0)
print('NOT REJECTED')
sys.exit(1)
