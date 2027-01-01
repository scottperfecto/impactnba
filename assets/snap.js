/* Snapshot images in the site's table style, drawn from the tables and charts on the page.
   SNAP.png({title, sub, note, after, sections: [{h, table: <table element>} | {h, svg: markup, w, h2: height}]}) -> PNG blob.
   Cell classes read from the page: l (left), b (group border), p / n (good / bad), net (semibold), thin (faded).
   SNAP.copy(o) copies the image, SNAP.save(o) downloads it. Frame, mark and watermark match wowy.html and index.html. */
window.SNAP = (() => {
  const URL_ = "impactnba.com", MINW = 800, F = "Inter, sans-serif", G = "'Space Grotesk', Inter, sans-serif", RH = 26;
  const LIGHT = { "var(--pos)": "#0b6f8f", "var(--neg)": "#ff2e7e", "var(--ink)": "#06222e", "var(--mut)": "#4c6873", "var(--line)": "#c4dfe8", "var(--card)": "#ffffff", "var(--bg)": "#dff1f7", "var(--s1)": "#03908b", "var(--s2)": "#ff9700", "var(--s3)": "#e0326a", "var(--s4)": "#4a3aa7", "var(--s5)": "#008300", "var(--s6)": "#2a78d6" };
  const today = () => new Date().toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  function mark(c, cx, cy, r, a = 1) {
    c.save(); c.globalAlpha = a * .92; c.fillStyle = "#0b6f8f"; c.beginPath(); c.arc(cx - .39 * r, cy, r, 0, 7); c.fill();
    c.globalAlpha = a * .82; c.fillStyle = "#ff2e7e"; c.beginPath(); c.arc(cx + .39 * r, cy, r, 0, 7); c.fill(); c.restore();
  }
  function frame(c, W, H, o) {
    c.fillStyle = "#fff"; c.fillRect(0, 0, W, H);
    c.fillStyle = "#06222e"; c.font = `700 20px ${G}`; c.fillText(o.title, 24, 38);
    c.fillStyle = "#4c6873"; c.font = `12px ${F}`; c.fillText(o.sub, 24, 58);
    if (o.note) { c.fillStyle = "#06222e"; c.font = `600 12px ${F}`; c.fillText(o.note, 24, 78); }
    c.fillStyle = "#06222e"; c.fillRect(0, H - 50, W, 50); mark(c, 36, H - 25, 11);
    c.fillStyle = "#fff"; c.font = `600 12px ${F}`; c.fillText("IMPACT model developed by Scott Perfecto. Follow on X @beermonkey", 58, H - 29);
    c.fillStyle = "#93b4c0"; c.font = `11px ${F}`; c.fillText(`Data: pbpstats.com/NBA.com · ${today()}`, 58, H - 12);
    c.textAlign = "right"; c.font = `700 16px ${G}`; c.fillStyle = "#fff"; c.fillText(URL_, W - 24, H - 19);
    let x = W - 24; for (const [t, f] of [["CT", "#06222e"], ["Δ", "#ff2e7e"], ["IMP", "#06222e"]]) { c.fillStyle = f; c.fillText(t, x, 38); x -= c.measureText(t).width; }
    c.textAlign = "left";
  }
  function layout(c, t) {
    const rows = [...t.rows].map(r => ({ head: r.parentNode.tagName === "THEAD", ref: r.classList.contains("ref"), sep: r.classList.contains("sep"),
      cells: [...r.cells].map(x => ({ t: x.textContent, n: x.colSpan, k: x.classList, bold: x.classList.contains("l") || x.classList.contains("net") })) }));
    const N = Math.max(...rows.map(r => r.cells.reduce((s, x) => s + x.n, 0))), w = new Array(N).fill(0), spans = [];
    for (const r of rows) { let i = 0; for (const x of r.cells) { x.i = i; c.font = `${r.head || x.bold ? "600 " : ""}${r.head ? 12 : 13}px ${F}`; const m = c.measureText(x.t).width + 18; if (x.n === 1) w[i] = Math.max(w[i], m); else spans.push([i, x.n, m]); i += x.n; } }
    for (const [i, n, m] of spans) { const have = w.slice(i, i + n).reduce((a, b) => a + b, 0); if (have < m) for (let k = i; k < i + n; k++) w[k] += (m - have) / n; }
    return { rows, w, W: w.reduce((a, b) => a + b, 0), H: rows.length * RH };
  }
  function table(c, L, y, W) {
    const extra = Math.max(0, W - 48 - L.W) / L.w.length, w = L.w.map(v => v + extra), X = [24]; w.forEach(v => X.push(X.at(-1) + v));
    L.rows.forEach((r, ri) => {
      const top = y + ri * RH, base = top + 17;
      if (r.sep) { c.fillStyle = "#93b4c0"; c.fillRect(24, top - 1.5, W - 48, 2); }
      for (const x of r.cells) {
        const a = X[x.i], b = X[x.i + x.n], k = x.k;
        if (k.contains("b")) { c.fillStyle = "#c4dfe8"; c.fillRect(a, top, 1.5, RH); }
        c.globalAlpha = k.contains("thin") ? .45 : 1;
        c.font = `${r.head || x.bold ? "600 " : ""}${r.head ? 12 : 13}px ${F}`;
        c.fillStyle = r.head ? (x.n > 1 ? "#06222e" : "#4c6873") : k.contains("p") ? "#0b6f8f" : k.contains("n") ? "#ff2e7e" : r.ref ? "#4c6873" : "#06222e";
        if (x.n > 1) { c.textAlign = "center"; c.fillText(x.t, (a + b) / 2, base); } else if (k.contains("l")) { c.textAlign = "left"; c.fillText(x.t, a, base); } else { c.textAlign = "right"; c.fillText(x.t, b - 9, base); }
        c.globalAlpha = 1; c.textAlign = "left";
      }
      c.fillStyle = "#c4dfe8"; c.fillRect(24, top + RH - 1, W - 48, 1);
    });
  }
  async function png(o) {
    try { await Promise.all(["700 20px 'Space Grotesk'", "13px Inter", "600 13px Inter"].map(f => document.fonts.load(f))); } catch (e) {}
    const cv = document.createElement("canvas"), c = cv.getContext("2d"), S = 2, HH = 30;
    const P = o.sections.map(s => s.table ? { s, ...layout(c, s.table) } : { s, W: s.w, H: s.height });
    c.font = `700 20px ${G}`; let W = Math.max(MINW, c.measureText(o.title).width + 130, ...P.map(p => p.W + 48));
    c.font = `600 12px ${F}`; W = Math.ceil(Math.max(W, c.measureText(o.sub).width + 48, c.measureText(o.note || "").width + 48));
    c.font = `12px ${F}`; const lines = []; let cur = "";
    for (const w of (o.after || "").split(" ")) { const t = cur ? cur + " " + w : w; if (c.measureText(t).width > W - 48) { lines.push(cur); cur = w; } else cur = t; } if (cur) lines.push(cur);
    const top = o.note ? 92 : 72, H = top + P.reduce((h, p) => h + p.H + (p.s.h ? HH : 0) + 14, 0) + (lines.length ? 17 * lines.length + 8 : 0) + 58;
    cv.width = W * S; cv.height = H * S; c.scale(S, S); frame(c, W, H, o);
    let y = top;
    for (const p of P) {
      if (p.s.h) { c.fillStyle = "#e6f3f8"; c.fillRect(24, y, W - 48, 24); c.fillStyle = "#06222e"; c.font = `700 14px ${G}`; c.textAlign = "center"; c.fillText(p.s.h, W / 2, y + 17); c.textAlign = "left"; y += HH; }
      if (p.s.table) table(c, p, y, W);
      else {
        let m = p.s.svg; for (const [k, v] of Object.entries(LIGHT)) m = m.split(k).join(v);
        const img = new Image(); img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(m); await img.decode(); c.drawImage(img, (W - p.W) / 2, y, p.W, p.H);
      }
      y += p.H + 14;
    }
    c.fillStyle = "#4c6873"; c.font = `12px ${F}`; lines.forEach((l, i) => c.fillText(l, 24, y + 8 + 17 * i));
    const r = Math.min(W * .2, (H - 120) * .38); mark(c, W / 2, 64 + (H - 114) / 2, r, .06);
    return new Promise((ok, no) => cv.toBlob(b => b ? ok(b) : no(new Error("no image")), "image/png"));
  }
  async function save(o) {
    const u = URL.createObjectURL(await png(o)), a = document.createElement("a");
    a.href = u; a.download = (o.title.replace(/[^\w\s-]/g, "").trim().replace(/\s+/g, "_").slice(0, 60) || "impact") + ".png";
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 4000); return "Saved";
  }
  async function copy(o) {
    if (!window.ClipboardItem || !navigator.clipboard?.write) return save(o);
    try { await navigator.clipboard.write([new ClipboardItem({ "image/png": png(o) })]); return "Copied"; } catch (e) { return save(o); }
  }
  return { png, copy, save };
})();
