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
  function stickyHead(el) {
    const box = document.createElement("div"); box.className = "scroll fhead"; box.setAttribute("aria-hidden", "true"); box.hidden = true;
    el.parentNode.insertBefore(box, el);
    let real = null, copy = null;
    const sync = () => {
      const t = el.querySelector("table"); real = t && t.tHead;
      if (!real || !real.rows.length) { box.hidden = true; return; }
      const r = el.getBoundingClientRect(), h = real.getBoundingClientRect().height;
      const show = r.top < 0 && r.bottom > h + 40;
      box.hidden = !show; if (!show) return;
      box.style.left = r.left + "px"; box.style.width = el.clientWidth + "px";
      if (copy) copy.style.transform = `translateX(${-el.scrollLeft}px)`;
    };
    const update = () => {
      const t = el.querySelector("table"); real = t && t.tHead; box.innerHTML = ""; copy = null;
      if (!real) return sync();
      copy = document.createElement("table"); copy.className = t.className; copy.style.width = t.getBoundingClientRect().width + "px"; copy.style.tableLayout = "fixed";
      const head = real.cloneNode(true); head.removeAttribute("id"); head.querySelectorAll("[id]").forEach(n => n.removeAttribute("id"));
      const src = [...real.querySelectorAll("th,td")], dst = [...head.querySelectorAll("th,td")];
      dst.forEach((c, i) => { if (src[i]) { const w = src[i].getBoundingClientRect().width; c.style.width = w + "px"; c.style.minWidth = w + "px"; c.style.maxWidth = w + "px"; } c.removeAttribute("tabindex"); });
      copy.append(head); box.append(copy);
      box.onclick = e => { const c = e.target.closest("th,td"); const i = dst.indexOf(c); if (i >= 0 && src[i]) src[i].click(); };
      sync();
    };
    window.addEventListener("scroll", sync, { passive: true }); window.addEventListener("resize", update);
    el.addEventListener("scroll", sync, { passive: true });
    if (window.ResizeObserver) new ResizeObserver(update).observe(el);
    update(); return update;
  }
  return { topScroll, pager, stickyHead };
})();
