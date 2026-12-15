/* Shared table helpers for impactnba.com: a horizontal scrollbar above wide tables, and page-by-page lists.
   TT.topScroll(scrollEl) -> update(): adds a scrollbar above scrollEl that mirrors its sideways scroll; call update()
   after the table re-renders. TT.pager(el, total, page, size, onPage): renders "‹ Prev · 1–50 of 3,380 · Next ›". */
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
  return { topScroll, pager };
})();
