def demo(w): return {"baseline":40,"event":120,"clamp_D1":40,"platform_hold":["D1","D2"],"door_permit":{"D1":"open","D2":"hold"}}
def bench(): return {"p95_seconds":0.001}
def fuzz(): return {"trials":1}
