const TOKEN = location.hash.slice(1) || sessionStorage.getItem("token") || "";
if (location.hash) { sessionStorage.setItem("token", TOKEN); history.replaceState(null, "", "/"); }
const $ = (s) => document.querySelector(s);
const NAMES = { grub: "GRUB 메뉴", boot: "부팅 중", shutdown: "종료 / 재시작", sddm: "시작 화면", login: "로그인 카드", wallpaper: "바탕화면", lock: "잠금화면" };
let S, tab = "images", timer, seq = 0, pending = Promise.resolve();

function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k.startsWith("on") ? e.addEventListener(k.slice(2), v) : k in e && k !== "list" ? (e[k] = v) : e.setAttribute(k, v);
  e.append(...kids.filter((k) => k != null)); return e;
}
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.hidden = false; clearTimeout(t.t); t.t = setTimeout(() => (t.hidden = true), 6000); }
async function api(method, path, body) {
  const r = await fetch("/api/" + path, { method, body, headers: { "X-Token": TOKEN } }).catch(() => { throw new Error("서버에 연결할 수 없습니다"); });
  if (r.ok) return r.headers.get("Content-Type").startsWith("image/") ? r.blob() : r.json();
  throw new Error((await r.json()).error);
}
async function setImage(img, path) { const url = URL.createObjectURL(await api("GET", path)); const old = img.src; img.src = url; if (old) URL.revokeObjectURL(old); }
function upload(path, file, onprogress) {  // XHR: fetch has no upload progress
  return new Promise((ok, no) => { const x = new XMLHttpRequest(); x.open("PUT", "/api/" + path); x.setRequestHeader("X-Token", TOKEN);
    x.upload.onprogress = (e) => onprogress?.(e.loaded / e.total); x.onerror = () => no(new Error("업로드가 끊겼습니다"));
    x.onload = () => { let d; try { d = JSON.parse(x.responseText); } catch { return no(new Error("서버 응답 오류")); } x.status === 200 ? ok(d) : no(new Error(d.error)); }; x.send(file); });
}
function dropzone(node, fn) {
  node.addEventListener("dragover", (e) => { e.preventDefault(); node.classList.add("over"); });
  node.addEventListener("dragleave", () => node.classList.remove("over"));
  node.addEventListener("drop", (e) => { e.preventDefault(); node.classList.remove("over"); if (e.dataTransfer.files.length) fn([...e.dataTransfer.files]); });
}
const picker = (text, accept, multiple, fn) => el("label", { className: "file" }, text, el("input", { type: "file", accept, multiple, onchange: (e) => { const f = [...e.target.files]; e.target.value = ""; if (f.length) fn(f); } }));

function renderTabs() {
  const tabs = [["images", "이미지"], ...S.schema.map((s) => [s.id, s.title]), ["apply", "적용"]];
  $("#tabs").replaceChildren(...tabs.map(([id, t]) => el("button", { role: "tab", "aria-selected": String(id === tab), onclick: () => { tab = id; render(); } }, t)));
}
function render() {
  renderTabs(); const sec = S.schema.find((s) => s.id === tab);
  $("main").classList.toggle("wide", !sec);
  if (sec) { renderForm(sec); $("#previews").replaceChildren(...sec.preview.map((n) => el("figure", { id: "p-" + n }, el("img", { alt: NAMES[n] + " 미리보기" }), el("figcaption", {}, NAMES[n])))); refresh(); }
  else (tab === "images" ? renderImages : renderApply)();
}
async function refresh() {
  const sec = S.schema.find((s) => s.id === tab); if (!sec) return; const my = ++seq;
  for (const n of sec.preview) { const f = $("#p-" + n); if (!f || my !== seq) return; f.classList.add("busy");
    try { await setImage(f.querySelector("img"), "preview/" + n); } catch (e) { toast(e.message); } finally { if (my === seq) f.classList.remove("busy"); } }
}
const dirty = {};
function change(sec, key, value) {
  S.config[sec][key] = value; (dirty[sec] ??= {})[key] = value; $("#saved").textContent = "저장 중…"; clearTimeout(timer); timer = setTimeout(flush, 350);
}
function flush() {
  clearTimeout(timer);
  return (pending = pending.then(async () => {
    const d = structuredClone(dirty); for (const k in dirty) delete dirty[k]; if (!Object.keys(d).length) return true;
    try { await api("PUT", "config", JSON.stringify(d)); $("#saved").textContent = "저장됨"; refresh(); return true; }
    catch (e) { $("#saved").textContent = "저장 안 됨"; toast(e.message); return false; }
  }));
}
function renderForm(sec) {
  const cfg = S.config[sec.id];
  const fields = sec.fields.map((f) => {
    const id = `f-${sec.id}-${f.key}`, set = (v) => change(sec.id, f.key, v), v = cfg[f.key];
    if (f.type === "bool") return el("div", { className: "field bool" }, el("input", { type: "checkbox", id, checked: v, onchange: (e) => set(e.target.checked) }), el("label", { htmlFor: id }, f.label));
    let input;
    if (f.type === "number") {
      const n = el("input", { type: "number", id, min: f.min, max: f.max, step: f.step, value: v }), r = el("input", { type: "range", min: f.min, max: f.max, step: f.step, "aria-label": f.label }); r.value = v;
      r.oninput = () => { n.value = r.value; n.removeAttribute("aria-invalid"); set(+r.value); };
      n.oninput = () => { const ok = n.value !== "" && n.checkValidity(); n.setAttribute("aria-invalid", String(!ok)); if (ok) { r.value = n.value; set(+n.value); } };
      input = el("div", { className: "pair" }, r, n);
    } else if (f.type === "color") {
      const t = el("input", { type: "text", id, value: v, maxLength: 7 }), p = el("input", { type: "color", value: v, "aria-label": f.label });
      p.oninput = () => { t.value = p.value; t.removeAttribute("aria-invalid"); set(p.value); };
      t.oninput = () => { const ok = /^#[0-9a-f]{6}$/i.test(t.value); t.setAttribute("aria-invalid", String(!ok)); if (ok) { p.value = t.value; set(t.value); } };
      input = el("div", { className: "pair color" }, p, t);
    } else if (f.type === "choice") { input = el("select", { id, onchange: (e) => set(e.target.value) }, ...f.options.map((o) => el("option", { value: o }, o === "emblem" ? "공식 엠블럼 (검은 배경 제거)" : o === "as-is" ? "그대로 사용" : o))); input.value = v; }
    else {
      input = el("input", { type: "text", id, value: v, maxLength: f.max ?? 40 });
      input.oninput = () => { const ok = f.type !== "cuts" || /^\s*(\d{1,2}\s*(,\s*\d{1,2}\s*)*)?$/.test(input.value); input.setAttribute("aria-invalid", String(!ok)); if (ok) set(input.value); };
    }
    return el("div", { className: "field" }, el("label", { htmlFor: id }, f.label), input);
  });
  $("#left").replaceChildren(el("h2", {}, sec.title), el("p", {}, "바꾸면 자동 저장되고, 시스템에는 '적용' 탭에서 반영됩니다."), ...fields,
    el("button", { onclick: async () => { if (!confirm(`${sec.title} 설정을 기본값으로 되돌릴까요?`)) return; try { await flush(); S = await api("POST", "reset/" + sec.id); render(); } catch (e) { toast(e.message); } } }, "기본값으로"));
}
function renderImages() {
  const bar = el("progress", { max: 1, value: 0, hidden: true });
  const goods = async (files) => {
    bar.hidden = false;
    for (const f of files) { bar.value = 0; try { S = await upload("goods", f, (p) => (bar.value = p)); toast(`${f.name}: ${S.imported.map((i) => S.slots.find((s) => s.id === i).label).join(", ")} 등록`); } catch (e) { toast(`${f.name}: ${e.message}`); } }
    renderImages();
  };
  const packs = [...new Set(S.slots.map((s) => s.pack))].join(", ");
  const box = el("div", { className: "drop" }, el("h2", {}, "디지털 굿즈 ZIP 올리기"),
    el("p", {}, "이 프로젝트에는 이미지가 들어 있지 않습니다. 공식 페이지에서 직접 받아 올려 주세요."),
    el("ol", {}, el("li", {}, el("a", { href: S.goods, target: "_blank", rel: "noreferrer" }, "공식 디지털 굿즈샵"), " 에서 ZIP 다운로드"), el("li", {}, `필요한 팩: ${packs}`), el("li", {}, "압축을 풀지 말고 여기에 끌어다 놓기 (필요한 이미지만 꺼냅니다)")),
    picker("ZIP 선택", ".zip", true, goods), bar);
  dropzone(box, goods);
  const cards = S.slots.map((s) => {
    const put = async ([f]) => { try { S = await upload("image/" + s.id, f); renderImages(); toast(`${s.label} 변경됨`); } catch (e) { toast(e.message); } };
    const thumb = el("div", { className: "thumb" }, s.ready ? el("img", { alt: s.label }) : "업로드 필요");
    if (s.ready) setImage(thumb.firstChild, "image/" + s.id).catch((e) => toast(e.message));
    const card = el("div", { className: "slot" }, thumb, el("h3", {}, s.label, el("span", { className: s.ready ? "ok" : "no" }, s.ready ? "준비됨" : "없음")), el("p", {}, `${s.hint}. 프리셋: ${s.pack} / ${s.file}`),
      picker(s.ready ? "바꾸기" : "이미지 선택", "image/png,image/jpeg,image/webp,image/bmp", false, put), " ",
      s.ready ? el("button", { onclick: async () => { if (!confirm(`${s.label} 이미지를 지울까요?`)) return; try { S = await api("DELETE", "image/" + s.id); renderImages(); } catch (e) { toast(e.message); } } }, "지우기") : null);
    dropzone(card, put); return card;
  });
  $("#left").replaceChildren(box, el("h2", {}, "이미지 직접 지정"), el("p", {}, "원하는 그림으로 칸마다 바꿀 수 있습니다. PNG, JPEG, WEBP, BMP / 64MB 이하"), el("div", { className: "slots" }, ...cards));
}
function renderApply() {
  const names = { grub: "GRUB 메뉴", boot: "부팅 / 종료 화면 (부팅 이미지 재빌드)", sddm: "로그인 화면", desktop: "바탕화면, 잠금화면, 아이콘" };
  const boxes = S.components.map((c) => { const miss = S.slots.filter((s) => s.use.includes(c) && !s.ready).map((s) => s.label);
    return el("div", { className: "field bool" }, el("input", { type: "checkbox", id: "c-" + c, value: c, checked: !miss.length, disabled: !!miss.length }), el("label", { htmlFor: "c-" + c }, names[c] + (miss.length ? ` - 업로드 필요: ${miss.join(", ")}` : ""))); });
  const log = el("pre", { hidden: true }), go = el("button", { className: "primary" }, "시스템에 적용");
  const poll = async () => { try { const j = await api("GET", "job"); if (j.state === "idle") return; log.hidden = false; log.textContent = j.log.join("\n") || "빌드 중…"; log.scrollTop = 1e9; go.disabled = j.state === "running";
      if (j.state === "running") { if (log.isConnected) setTimeout(poll, 700); } else log.textContent += j.state === "done" ? "\n\n완료. 재부팅하면 전체 화면을 볼 수 있습니다." : "\n\n실패했습니다. 위 메시지를 확인하세요."; } catch (e) { toast(e.message); go.disabled = false; } };
  go.onclick = async () => { const comps = boxes.map((b) => b.firstChild).filter((i) => i.checked).map((i) => i.value); if (!comps.length) return toast("적용할 항목을 골라 주세요");
    if (!(await flush()) || !confirm("선택한 항목을 이 컴퓨터에 적용할까요? 암호 창이 뜰 수 있습니다.")) return; go.disabled = true; try { await api("POST", "apply", JSON.stringify(comps)); poll(); } catch (e) { toast(e.message); go.disabled = false; } };
  $("#left").replaceChildren(el("h2", {}, "적용"), el("p", {}, "바꾸는 파일은 먼저 백업하고, 실패하면 자동으로 되돌립니다. 원래대로 돌리려면 터미널에서 ./ba-theme uninstall"), ...boxes, go, log); poll();
}
window.addEventListener("beforeunload", (e) => { if (Object.keys(dirty).length) e.preventDefault(); });
window.addEventListener("dragover", (e) => e.preventDefault()); window.addEventListener("drop", (e) => e.preventDefault());
api("GET", "state").then((s) => { S = s; render(); }).catch((e) => $("#left").replaceChildren(el("h2", {}, "열 수 없습니다"), el("p", {}, e.message)));
