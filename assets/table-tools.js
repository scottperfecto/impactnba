/* Shared table helpers for impactnba.com: a horizontal scrollbar above wide tables, and page-by-page lists.
   TT.topScroll(scrollEl) -> update(): adds a scrollbar above scrollEl that mirrors its sideways scroll; call update()
   after the table re-renders. TT.stickyHead(scrollEl) -> update(): keeps a copy of the table's header pinned to the top
   of the window while the table scrolls past, in step with its sideways scroll; clicks on it go to the real header.
   TT.pager(el, total, page, size, onPage): renders "‹ Prev · 1–50 of 3,380 · Next ›". */
window.TT = (() => {
  function topScroll(el) {
    const bar = document.createElement("div"); bar.className = "tscroll"; bar.setAttribute("aria-hidden", "true");
    const inner = document.createElement("div"); bar.append(inner); el.parentNode.insertBefore(bar, el);
    let lock = false;
    bar.addEventListener("scroll", () => { if (lock) return; lock = true; el.scrollLeft = bar.scrollLeft; lock = false; });
    el.addEventListener("scroll", () => { if (lock) return; lock = true; bar.scrollLeft = el.scrollLeft; lock = false; });
    const update = () => { inner.style.width = el.scrollWidth + "px"; bar.hidden = el.scrollWidth <= el.clientWidth + 1; bar.scrollLeft = el.scrollLeft; };
    if (window.ResizeObserver) new ResizeObserver(update).observe(el);
    update(); return update;
  }
  function pager(el, total, page, size, onPage) {
    const pages = Math.max(1, Math.ceil(total / size)); page = Math.min(Math.max(0, page), pages - 1);
    if (total <= size) { el.innerHTML = ""; el.hidden = true; return page; }
    el.hidden = false;
    const a = page * size + 1, b = Math.min(total, (page + 1) * size);
    el.innerHTML = `<button class="btn" type="button" data-pg="${page - 1}" ${page ? "" : "disabled"}>‹ Prev</button><span>${a.toLocaleString()}–${b.toLocaleString()} of ${total.toLocaleString()}</span><button class="btn" type="button" data-pg="${page + 1}" ${page < pages - 1 ? "" : "disabled"}>Next ›</button>`;
    el.onclick = e => { const btn = e.target.closest("button[data-pg]"); if (btn && !btn.disabled) onPage(+btn.dataset.pg); };
    return page;
  }
  // Pinned headers. One shared listener drives every instance; instances whose table has left the page are dropped.
  // opts.root: the element that scrolls (default: the window), opts.hide(): true while another header should own the top.
  const heads = [];
  const syncAll = () => { for (let k = heads.length - 1; k >= 0; k--) { if (!heads[k].el.isConnected) { heads[k].box.remove(); heads.splice(k, 1); } else heads[k].sync(); } };
  window.addEventListener("scroll", syncAll, { passive: true }); window.addEventListener("resize", () => heads.forEach(h => h.update()));
  function stickyHead(el, opts = {}) {
    if (!el) return () => {};
    const old = heads.find(h => h.el === el); if (old) { old.update(); return old.update; }
    const box = document.createElement("div"); box.className = "scroll fhead"; box.setAttribute("aria-hidden", "true"); box.hidden = true;
    el.parentNode.insertBefore(box, el);
    let real = null, copy = null;
    const h = { el, box, opts };
    h.top = () => { const r = opts.root; return r ? Math.max(0, r.getBoundingClientRect().top) : 0; };
    h.sync = () => {
      const t = el.querySelector("table"); real = t && t.tHead;
      if (!real || !real.rows.length || (opts.hide && opts.hide())) { box.hidden = true; return; }
      const r = el.getBoundingClientRect(), hh = real.getBoundingClientRect().height, top = h.top();
      const show = r.top < top && r.bottom > top + hh + 40;
      box.hidden = !show; if (!show) return;
      box.style.top = top + "px"; box.style.left = r.left + "px"; box.style.width = el.clientWidth + "px";
      if (copy) copy.style.transform = `translateX(${-el.scrollLeft}px)`;
    };
    h.update = () => {
      const t = el.querySelector("table"); real = t && t.tHead; box.innerHTML = ""; copy = null;
      if (!real) return h.sync();
      copy = document.createElement("table"); copy.className = t.className; copy.style.width = t.getBoundingClientRect().width + "px"; copy.style.tableLayout = "fixed";
      const head = real.cloneNode(true); head.removeAttribute("id"); head.querySelectorAll("[id]").forEach(n => n.removeAttribute("id"));
      const src = [...real.querySelectorAll("th,td")], dst = [...head.querySelectorAll("th,td")];
      dst.forEach((c, i) => { if (src[i]) { const w = src[i].getBoundingClientRect().width; c.style.width = w + "px"; c.style.minWidth = w + "px"; c.style.maxWidth = w + "px"; } c.removeAttribute("tabindex"); });
      copy.append(head); box.append(copy);
      box.onclick = e => { const c = e.target.closest("th,td"); const i = dst.indexOf(c); if (i >= 0 && src[i]) src[i].click(); };
      h.sync();
    };
    el.addEventListener("scroll", h.sync, { passive: true });
    if (opts.root) opts.root.addEventListener("scroll", h.sync, { passive: true });
    if (window.ResizeObserver) new ResizeObserver(() => h.update()).observe(el);
    heads.push(h); h.update(); return h.update;
  }
  // true while an open card (an element matching sel) covers the top of the window: its own headers take the top then
  const cardAtTop = sel => () => [...document.querySelectorAll(sel)].some(c => { const r = c.getBoundingClientRect(); return r.top < 60 && r.bottom > 60; });
  return { topScroll, pager, stickyHead, cardAtTop };
})();
