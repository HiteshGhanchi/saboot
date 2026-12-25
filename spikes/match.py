"""Give each finished turn to the clip that was playing when it arrived (clips are 2.2 s apart).
If its last word clearly ended before that clip began, it was a late result for the clip before."""
def owner(plan, t, m, svc):
    W = m.get("words") or []; e = W[-1]["end"]/(1000 if svc == "assemblyai" else 1) if W else t
    k = max([i for i, p in enumerate(plan) if p["start"]+.25 <= t], default=0)
    return plan[k-1] if k and e < plan[k]["start"]-.3 else plan[k]
def finished(msgs):
    """Finished turns. If the final message is empty although partial text had arrived for that turn, keep the last partial."""
    last = {}
    for t, m in msgs:
        dg, aa = m.get("type") == "TurnInfo", m.get("type") == "Turn"
        if not (dg or aa): continue
        k = m.get("turn_index") if dg else m.get("turn_order"); text = (m.get("transcript") or "").strip()
        if text: last[k] = m
        if (dg and m.get("event") == "EndOfTurn") or (aa and m.get("end_of_turn")):
            if text or k in last: yield t, (m if text else last[k])
