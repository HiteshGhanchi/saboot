/* GitHub Pages has no server, so there the call page and the console play recordings instead.
   This stands in for fetch and WebSocket. REC is made by web/pages.py from real runs of the server code. */
(() => {
  const id = i => document.getElementById(i), later = (f, ms) => setTimeout(f, ms)
  const reply = (body, ok = true) => Promise.resolve(new Response(JSON.stringify(body), {status: ok ? 200 : 409, headers: {"Content-Type": "application/json"}}))
  const say = t => { const e = id("state") || id("msg"); later(() => { e.textContent = t }, 60) }
  const only = "This page plays a recording. Run Saboot yourself to try this."
  const calls = Object.fromEntries((REC.calls || []).map(c => [c.case_id, {...c, at: 0, receipt: c.hello.at(-1).receipt}]))
  let ws

  window.fetch = (url, o = {}) => {
    const post = o.method == "POST", part = url.split("/").filter(Boolean)
    if (url == "/api/orders") return reply(REC.orders)
    if (url == "/api/status") return reply({voice: false, why: "recorded call"})
    if (url == "/api/calls") { const c = Object.values(calls).find(c => c.order == JSON.parse(o.body).order_id); c.at = 0; c.receipt = c.hello.at(-1).receipt; return reply({case_id: c.case_id, token: "recording"}) }
    if (part[1] == "cases") {
      const c = calls[part[2]]
      if (!post) return reply(c.receipt)
      if (part[3] == "photo" && ws && ws.step()?.photo) { ws.play(); return reply({ok: true}) }
      say(only); return reply({detail: only}, false)
    }
    if (url == "/api/console") return reply(REC.console)
    if (part[1] == "console" && part[3] == "photo") return new Promise(done => {
      const c = document.createElement("canvas"); c.width = 480; c.height = 320; const x = c.getContext("2d")
      x.fillStyle = "#e8ecee"; x.fillRect(0, 0, 480, 320); x.fillStyle = "#16232b"; x.font = "24px sans-serif"; x.fillText("Sample photo", 60, 160); c.toBlob(b => done(new Response(b)))
    })
    if (part[1] == "console" && !post) return reply(REC.cases[part[2]])
    say(only); return reply({detail: only}, false)
  }

  window.WebSocket = class {
    constructor(url) { this.c = calls[url.match(/\/ws\/(\d+)/)[1]]; this.readyState = 0; ws = this; later(() => { if (ws != this) return; this.readyState = 1; this.onopen(); this.give(this.c.hello) }, 200) }
    step() { return this.busy ? null : this.c.steps[this.c.at] }
    close() { this.readyState = 3; if (ws == this) ws = null; id("msg").value = ""; id("msg").readOnly = false; id("msg").placeholder = "Or type here" }
    send(raw) {
      const m = JSON.parse(raw), s = this.step(); if (!s || m.type == "played") return
      if (m.type == "tap" && s.consent != (m.yes ? "yes" : "no")) return say("In this recording the customer answers with the line below. Press Send.")
      if (!s.photo) this.play()
    }
    play() { const s = this.step(); this.c.at++; this.give(s.messages) }
    give(messages) {
      this.busy = true; let wait = 0; id("msg").readOnly = true; id("send").disabled = true
      for (const m of messages) { later(() => { if (ws != this) return; if (m.receipt) this.c.receipt = m.receipt; this.onmessage({data: JSON.stringify(m)}) }, wait); wait += m.type == "heard" ? 700 : m.type == "say" ? 500 : 0 }
      later(() => { if (ws != this) return; this.busy = false; this.ready() }, wait + 80)
    }
    ready() {
      const s = this.step(), box = id("msg"); box.value = s && !s.photo ? s.say : ""; id("send").disabled = !s || !!s.photo
      box.placeholder = !s ? "End of this recording" : "Add the photo above to go on"
      say(!s ? "End of this recording. Start it again or pick another order." : s.photo ? "Add a photo to go on" : "Press Send to say the customer's next line")
    }
  }
})()
