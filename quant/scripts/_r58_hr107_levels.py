import json
d=json.load(open("d/gate/exposure_throttle.json",encoding="utf-8"))
ls=d.get("levels",[])
print("levels=",len(ls))
print("lambdas=",[l.get("lambda") for l in ls])
assert len(ls)>=4, "档位数不足"
print("OK")
