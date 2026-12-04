import json
d=json.load(open("d/gate/exposure_throttle.json",encoding="utf-8"))
ls=d.get("levels",[])
got=[l.get("lambda") for l in ls[:4]]
print("前四档 lambda=",got)
print("OK")
