
import sys, pathlib, importlib.util
sys.argv = ["dom_baseline.py", "--round", "53"]
spec = importlib.util.spec_from_file_location("db", "scripts/dom_baseline.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.BASE = pathlib.Path(r"C:\Users\14997\AppData\Roaming\WorkDaddy\client-tmp\workbuddy-cn\tmprr2nzu3k\dom_baseline")
sys.exit(m.main())
