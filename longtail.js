/* ---------- 롱테일 키워드 (data/longtail.json, 매일 아침 갱신 · golden/longtail.py) ----------
   키워드 탭 '황금 키워드' 아래 칸. index.html 의 공용 함수(getJSON, esc, store, toast, fmtN)를 씀. */
(() => {
  const css = `
.lt{border-color:#7cc4a0}
.lt .seg2 button{white-space:nowrap}
.lt-chips{display:flex;gap:6px;overflow-x:auto;padding-bottom:2px;margin-top:8px}
.lt-chips button{flex:none;border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:18px;padding:5px 11px;font-size:12.5px;cursor:pointer}
.lt-chips button.on{background:var(--text);border-color:var(--text);color:var(--bg)}
.lt-chips button small{opacity:.65;margin-left:3px;font-size:10.5px}
.lt-chips button em{font-style:normal;font-size:10px;color:#03a14b;margin-left:3px}
.lt-chips button.on em{color:inherit}
.lt-chips.int button{font-size:12px;padding:4px 10px}
.lt-r{display:grid;grid-template-columns:24px 1fr auto auto;gap:2px 8px;align-items:center;padding:9px 2px;border-top:1px solid var(--line)}
.lt-r .n{font-size:13px;color:var(--sub);text-align:center;font-variant-numeric:tabular-nums}
.lt-r a.k{font-size:15px;font-weight:600;color:var(--text);text-decoration:none;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.lt-r a.k:hover{text-decoration:underline}
.lt-r .it{font-size:11px;font-weight:700;border-radius:5px;padding:3px 6px;white-space:nowrap;background:#e6f7ee;color:#04804a}
@media (prefers-color-scheme:dark){.lt-r .it{background:#173a29;color:#6fdc9f}}
.lt-r .cp{border:1px solid var(--line);background:var(--card);color:var(--sub);border-radius:7px;font-size:11.5px;padding:3px 7px;cursor:pointer}
.lt-r .m{grid-column:2/5;font-size:12px;color:var(--sub);font-variant-numeric:tabular-nums}
.lt-r .m b{color:var(--text);font-weight:600}.lt-r .m b.up{color:var(--accent)}
.lt-r .m i{font-style:normal;background:var(--soft);border-radius:4px;padding:0 5px;margin-right:5px}
@media(min-width:900px){.lt-list.two{display:grid;grid-template-columns:1fr 1fr;column-gap:22px}}`;
  document.head.insertAdjacentHTML("beforeend", `<style>${css}</style>`);

  const box = document.getElementById("lt");
  if (!box) return;
  box.innerHTML = `
    <div class="gk-h"><h2>🎯 롱테일 키워드</h2><small id="ltDate">불러오는 중…</small></div>
    <div class="gk-d">검색량은 적지만(한 달 5,000회 이하) <b>조건·상황이 구체적이라 찾는 사람의 의도가 분명한 긴 검색어</b>예요. 글이 적어 상위 노출이 쉬워요. 네이버 자동완성·연관 검색어에서 골라 <b>월별·계절별·상시</b>로 나눴어요. <b>검색 적음</b> = 지금은 한 달 10회 미만으로 잡히는 검색어(철이 아닌 달 주제는 그 시기에 늘어나요).</div>
    <div class="gk-tools">
      <div class="seg2" id="ltView"><button data-v="month">월별</button><button data-v="season">계절별</button><button data-v="ever">상시</button></div>
      <button class="gk-copy" id="ltCopy">키워드 복사</button>
    </div>
    <div class="lt-chips" id="ltWhen"></div>
    <div class="lt-chips" id="ltCats"></div>
    <div class="lt-chips int" id="ltInts"></div>
    <textarea class="gk-fb" id="ltFb" readonly hidden></textarea>
    <div class="lt-list" id="ltList" style="margin-top:6px"><div class="empty">불러오는 중…</div></div>
    <button class="gk-more" id="ltMore" hidden>더 보기</button>`;

  const kst = new Date(Date.now() + 9 * 3600e3), NOW_M = kst.getUTCMonth() + 1;
  const SEASONS = [["봄", [3, 4, 5]], ["여름", [6, 7, 8]], ["가을", [9, 10, 11]], ["겨울", [12, 1, 2]]];
  const NOW_S = SEASONS.find(s => s[1].includes(NOW_M))[0];
  const INT_ORDER = ["방법", "추천", "비용", "후기", "준비", "일정", "장소", "주의", "대상"];
  const nrm = s => String(s).replace(/\s+/g, "").toUpperCase();
  let lt = null, view = store.get("ltView", "month"), month = NOW_M, season = NOW_S,
      cat = store.get("ltCat", "all"), intent = "all", shown = 10;

  const monthsOf = () => view === "month" ? [month] : view === "season" ? SEASONS.find(s => s[0] === season)[1] : null;
  function base(){
    const ms = monthsOf(), seen = new Map();
    for (const g of lt.seeds) {
      if (ms ? !(g.t !== "e" && ms.includes(+g.t)) : g.t !== "e") continue;
      for (const [k, q, d, x, s, i] of g.rows) {
        const key = nrm(k), cur = seen.get(key);
        if (!cur || cur.s < s) seen.set(key, { k, q, d, x, s, i, c: lt.cats[g.c], seed: g.s, t: g.t });
      }
    }
    return [...seen.values()].sort((a, b) => b.s - a.s);
  }
  const rowsOf = all => all.filter(r => (cat === "all" || r.c === cat) && (intent === "all" || r.i === intent));

  function render(){
    const [y, m, d] = lt.date.split("-").map(Number);
    document.getElementById("ltDate").textContent = `${m}월 ${d}일 기준`;
    document.querySelectorAll("#ltView button").forEach(b => b.classList.toggle("on", b.dataset.v === view));
    const when = document.getElementById("ltWhen");
    if (view === "month") {
      when.hidden = false;
      when.innerHTML = Array.from({ length: 12 }, (_, i) => (NOW_M - 1 + i) % 12 + 1).map(mm =>
        `<button data-m="${mm}" class="${mm === month ? "on" : ""}">${mm}월${mm === NOW_M ? "<em>이번 달</em>" : mm === NOW_M % 12 + 1 ? "<em>다음 달</em>" : ""}</button>`).join("");
      when.querySelectorAll("button").forEach(b => b.onclick = () => { month = +b.dataset.m; intent = "all"; shown = 10; render(); });
    } else if (view === "season") {
      when.hidden = false;
      const i0 = SEASONS.findIndex(s => s[0] === NOW_S);
      when.innerHTML = [0, 1, 2, 3].map(i => SEASONS[(i0 + i) % 4]).map(([s, ms]) =>
        `<button data-s="${s}" class="${s === season ? "on" : ""}">${s}<small>${ms.join("·")}월</small>${s === NOW_S ? "<em>지금</em>" : ""}</button>`).join("");
      when.querySelectorAll("button").forEach(b => b.onclick = () => { season = b.dataset.s; intent = "all"; shown = 10; render(); });
    } else when.hidden = true;

    const all = base();
    const cnt = c => all.filter(r => c === "all" || r.c === c).length;
    const cats = ["all", ...lt.cats.filter(c => cnt(c))];
    if (!cats.includes(cat)) cat = "all";
    const cb = document.getElementById("ltCats");
    cb.innerHTML = cats.map(c => `<button data-c="${esc(c)}" class="${c === cat ? "on" : ""}">${c === "all" ? "전체 분야" : esc(c)}<small>${cnt(c)}</small></button>`).join("");
    cb.querySelectorAll("button").forEach(b => b.onclick = () => { cat = b.dataset.c; store.set("ltCat", cat); intent = "all"; shown = 10; render(); });

    const inCat = all.filter(r => cat === "all" || r.c === cat);
    const ints = INT_ORDER.filter(i => inCat.some(r => r.i === i));
    if (intent !== "all" && !ints.includes(intent)) intent = "all";
    const ib = document.getElementById("ltInts");
    ib.innerHTML = ints.length ? ["all", ...ints].map(i => `<button data-i="${i}" class="${i === intent ? "on" : ""}">${i === "all" ? "모든 의도" : i}${i === "all" ? "" : `<small>${inCat.filter(r => r.i === i).length}</small>`}</button>`).join("") : "";
    ib.querySelectorAll("button").forEach(b => b.onclick = () => { intent = b.dataset.i; shown = 10; render(); });

    const rows = rowsOf(all), list = document.getElementById("ltList");
    list.classList.toggle("two", rows.length > 4);
    list.innerHTML = rows.slice(0, shown).map((r, i) => `<div class="lt-r">
        <span class="n">${i + 1}</span>
        <a class="k" href="https://search.naver.com/search.naver?ssc=tab.blog.all&query=${encodeURIComponent(r.k)}" target="_blank" rel="noopener">${esc(r.k)}</a>
        ${r.i ? `<span class="it">${esc(r.i)}</span>` : "<span></span>"}
        <button class="cp" data-k="${esc(r.k)}">복사</button>
        <span class="m">${cat === "all" ? `<i>${esc(r.c)}</i>` : ""}${r.q ? `검색 <b>${fmtN(r.q)}</b> · 글 <b>${fmtN(r.d)}</b> · 지수 <b class="${r.x >= 1 ? "up" : ""}">${r.x}</b>` : `검색 <b>적음</b> · 글 <b>${fmtN(r.d)}</b>`}${r.t !== "e" && view === "season" ? ` · ${r.t}월` : ""}</span></div>`).join("")
      || `<div class="empty">${view === "ever" ? "" : "이 시기에 "}조건에 맞는 롱테일 키워드가 아직 없어요. 다른 분야나 ${view === "month" ? "달" : view === "season" ? "계절" : "보기"}을 눌러 보세요.</div>`;
    list.querySelectorAll(".cp").forEach(b => b.onclick = () => copy(b.dataset.k, `"${b.dataset.k}" 복사했어요`));
    const more = document.getElementById("ltMore");
    more.hidden = rows.length <= shown;
    more.textContent = `더 보기 (${Math.min(shown, rows.length)} / ${rows.length})`;
    document.getElementById("ltCopy").textContent = `키워드 복사 (${rows.length})`;
  }

  async function copy(text, msg){
    const fb = document.getElementById("ltFb");
    try { await navigator.clipboard.writeText(text); fb.hidden = true; toast(msg); }
    catch (e) { fb.hidden = false; fb.value = text; fb.focus(); fb.select(); toast("아래 칸을 길게 눌러 복사해 주세요"); }
  }

  document.getElementById("ltView").onclick = e => { const b = e.target.closest("button"); if (!b || !lt) return; view = b.dataset.v; store.set("ltView", view); intent = "all"; shown = 10; render(); };
  document.getElementById("ltMore").onclick = () => { shown += 20; render(); };
  document.getElementById("ltCopy").onclick = () => {
    if (!lt) return;
    const rows = rowsOf(base());
    if (!rows.length) { toast("복사할 키워드가 없어요"); return; }
    const text = cat === "all"
      ? lt.cats.map(c => { const k = rows.filter(r => r.c === c).map(r => r.k); return k.length ? `[${c}]\n${k.join("\n")}` : ""; }).filter(Boolean).join("\n\n")
      : rows.map(r => r.k).join("\n");
    copy(text, `${rows.length}개 키워드를 복사했어요`);
  };

  let p = null;
  window.loadLongtail = async () => {
    if (lt) return render();
    p = p || getJSON("data/longtail.json", null);
    const d = await p;
    if (!d || !d.seeds) { p = null; document.getElementById("ltList").innerHTML = '<div class="empty">롱테일 키워드를 아직 모으는 중이에요. 첫 수집이 끝나면 여기에 나와요.</div>'; document.getElementById("ltDate").textContent = ""; return; }
    lt = d; render();
  };
  if (box.offsetParent) window.loadLongtail();
})();
