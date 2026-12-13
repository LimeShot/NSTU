/* store.jsx — общее динамическое состояние всего прототипа.

   Датасет НЕ существует до импорта. На экране «Импорт» система
   подгружает заготовленный датасет (PREPARED) в состояние — без
   реальной загрузки файла. После этого всё считается от живых строк:
   обзор, таблица, разметка, генерация, экспорт.

   Поток данных:
     Импорт  → rows наполняются заготовленным набором
     Таблица → поиск / фильтры / выделение / отметки / удаление правят rows
     Разметка→ редактирование одной строки rows
     Генерация → параметры (params) собирают промпт и партию
     Проверка → принять/отклонить → принятые добавляются в rows
     Экспорт → опции (exp) определяют состав, скачивание реального файла
*/

/* ===================================================================
   Заготовленный датасет — подгружается при импорте
   =================================================================== */
const PREPARED = [
  // ——— реальные строки ———
  { t: "Доставка пришла на день раньше, упаковано отлично", s: "positive", obj: "доставка", ot: "продукт", kind: "real", reviewed: true },
  { t: "Приложение постоянно вылетает при оплате картой", s: "negative", obj: "приложение", ot: "продукт", kind: "real", reviewed: true },
  { t: "Качество упало по сравнению с прошлым годом", s: "negative", obj: "качество", ot: "продукт", kind: "real", reviewed: true },
  { t: "Курьер был вежлив, но опоздал почти на час", s: "neutral", obj: "доставка", ot: "человек", kind: "real", reviewed: false },
  { t: "Очень довольна поддержкой, ответили за минуту!", s: "positive", obj: "поддержка", ot: "организация", kind: "real", reviewed: true },
  { t: "Цена средняя по рынку, ничего особенного", s: "neutral", obj: "цена", ot: "продукт", kind: "real", reviewed: false },
  { t: "Деньги списали дважды, а заказ так и не оформился", s: "negative", obj: "оплата", ot: "продукт", kind: "real", reviewed: false },
  { t: "Спасибо за быстрый возврат средств без лишних вопросов", s: "positive", obj: "поддержка", ot: "организация", kind: "real", reviewed: true },
  { t: "Товар полностью соответствует описанию на сайте", s: "positive", obj: "качество", ot: "продукт", kind: "real", reviewed: true },
  { t: "Не смог дозвониться в поддержку за весь день", s: "negative", obj: "поддержка", ot: "организация", kind: "real", reviewed: false },
  { t: "Нормально", s: "neutral", obj: "", ot: "", kind: "real", reviewed: false },
  { t: "Упаковка повреждена при доставке, угол смят", s: "negative", obj: "доставка", ot: "продукт", kind: "real", reviewed: false },
  { t: "Приложение удобное, всё интуитивно понятно", s: "positive", obj: "приложение", ot: "продукт", kind: "real", reviewed: true },
  { t: "Заказ как заказ, особых впечатлений не оставил", s: "neutral", obj: "", ot: "", kind: "real", reviewed: false },
  { t: "Сложно сказать однозначно, ощущения смешанные", s: null, obj: "", ot: "", kind: "real", reviewed: false },
  { t: "Оплата прошла быстро и без каких-либо проблем", s: "positive", obj: "оплата", ot: "продукт", kind: "real", reviewed: true },
  { t: "Постоянные технические сбои на сайте в час пик", s: "negative", obj: "сайт", ot: "продукт", kind: "real", reviewed: false },
  { t: "Доставка пришла на день раньше, упаковано отлично", s: "positive", obj: "доставка", ot: "продукт", kind: "real", reviewed: false, dup: true },
  { t: "Зависит от ситуации", s: null, obj: "", ot: "", kind: "real", reviewed: false },
  { t: "Менеджер помог подобрать подходящий тариф", s: "positive", obj: "поддержка", ot: "человек", kind: "real", reviewed: false },
  { t: "Качество на высоте, рекомендую к покупке", s: "positive", obj: "качество", ot: "продукт", kind: "real", reviewed: true },
  { t: "Доставку задержали на целую неделю без объяснений", s: "negative", obj: "доставка", ot: "продукт", kind: "real", reviewed: false },
  { t: "Интерфейс перегружен, сложно найти нужную кнопку", s: "negative", obj: "интерфейс", ot: "продукт", kind: "real", reviewed: false },
  { t: "Всё устроило, претензий к сервису нет", s: "positive", obj: "", ot: "", kind: "real", reviewed: false },
  // ——— синтетика из прежних запусков (часть заготовленного набора) ———
  { t: "Сервис работает стабильно, в целом нейтральное впечатление", s: "neutral", obj: "сервис", ot: "продукт", kind: "synth", reviewed: false, v: "v3" },
  { t: "Нормальный продукт за свои деньги, без особого восторга", s: "neutral", obj: "качество", ot: "продукт", kind: "synth", reviewed: true, v: "v2" },
  { t: "Поддержка решила вопрос моментально, остался доволен", s: "positive", obj: "поддержка", ot: "организация", kind: "synth", reviewed: false, v: "v3" },
  { t: "Оплата второй день не проходит, очень неудобно", s: "negative", obj: "оплата", ot: "продукт", kind: "synth", reviewed: false, v: "v3" },
];

/* ===================================================================
   Пулы для генерации — из параметров собирается партия
   =================================================================== */
const GEN_POOL = {
  positive: [
    { t: "Поддержка ответила мгновенно и решила вопрос с возвратом за пару минут.", th: "поддержка" },
    { t: "Доставка стала заметно быстрее после обновления логистики в регионе.", th: "доставка" },
    { t: "Оплата прошла с первого раза, чек сразу пришёл на почту — удобно.", th: "оплата" },
    { t: "Качество приятно удивило, заказываю уже третий раз без нареканий.", th: "качество" },
    { t: "Приложение обновили — пользоваться стало намного удобнее.", th: "приложение" },
  ],
  negative: [
    { t: "Оплата картой второй день не проходит — теряю время на ровном месте.", th: "оплата" },
    { t: "Деньги списали дважды, а заказ так и не оформился — поддержка молчит.", th: "оплата" },
    { t: "Курьер опоздал на три часа и даже не предупредил о задержке.", th: "доставка" },
    { t: "За полгода это уже второй бракованный заказ — качество явно просело.", th: "качество" },
    { t: "Дозвониться в поддержку невозможно — бот гоняет по кругу.", th: "поддержка" },
    { t: "Приложение зависает на этапе оплаты, приходится начинать всё заново.", th: "оплата" },
    { t: "Заказ потеряли на складе и третий день не могут найти.", th: "доставка" },
    { t: "Сайт лёг в самый разгар распродажи, оформить ничего не успел.", th: "сайт" },
  ],
  neutral: [
    { t: "Сервис работает как обычно, особых изменений не заметил.", th: "—" },
    { t: "Цена средняя по рынку, набор функций стандартный.", th: "качество" },
    { t: "Доставку перенесли на день, по срокам в пределах нормы.", th: "доставка" },
    { t: "Функционал стандартный, ничего лишнего и ничего нового.", th: "—" },
    { t: "Сервис.", th: "—" },
  ],
};

/* ===================================================================
   Значения по умолчанию для параметров генерации и экспорта
   =================================================================== */
const PARAMS_DEFAULT = {
  name: "",
  counts: { positive: 3, negative: 6, neutral: 3 },
  styles: ["короткое сообщение", "новостной"],
  formality: "n",
  themes: ["доставка", "оплата"],
  context: "федеральный",
  extraStyles: [],
  extraThemes: [],
  extraContexts: [],
  fewshot: "proj",
  custom: ["длина: 1–3 предложения", "без эмодзи", "упоминать объект оценки"],
  manual: false,
  manualText: null,
};
const STYLE_OPTS = ["короткое сообщение", "развёрнутая запись", "новостной", "отзыв"];
const THEME_OPTS = ["доставка", "оплата", "поддержка", "качество"];
const CONTEXT_OPTS = ["локальный", "федеральный", "международный", "без контекста"];
const FORMALITY = { i: "разговорная", n: "нейтральная", f: "официальная" };

const EXPORT_DEFAULT = {
  composition: "both",      // real | synth | both
  onlyConfirmed: true,
  format: "jsonl",          // csv | json | jsonl
  meta: { prompt: true, history: true, status: false },
};

/* ===================================================================
   Стор
   =================================================================== */
const LS_KEY = "tonlab_store_v3";
let __seq = 0;
const uid = (p) => `${p}-${Date.now().toString(36)}-${(__seq++).toString(36)}`;

/* транзитные ключи — живут только в сессии, в localStorage не пишутся */
const TRANSIENT_KEYS = ["toast", "importing", "generating"];

const Store = {
  state: {
    imported: false,
    datasetSource: null,
    rows: [],
    generated: null,
    annId: null,
    params: PARAMS_DEFAULT,
    promptVersions: [],
    activePromptVersion: null,
    exp: EXPORT_DEFAULT,
    toast: null,          // { id, msg, action: { label, run } }
    importing: null,      // { pct, label } — имитация чтения файла
    generating: null,     // { done, total } — имитация работы модели
  },
  listeners: new Set(),

  load() {
    try {
      const raw = localStorage.getItem(LS_KEY);
      if (raw) {
        const saved = JSON.parse(raw);
        TRANSIENT_KEYS.forEach((k) => delete saved[k]);
        this.state = {
          ...this.state,
          ...saved,
          params: { ...PARAMS_DEFAULT, ...(saved.params || {}), counts: { ...PARAMS_DEFAULT.counts, ...((saved.params || {}).counts || {}) } },
          exp: { ...EXPORT_DEFAULT, ...(saved.exp || {}), meta: { ...EXPORT_DEFAULT.meta, ...((saved.exp || {}).meta || {}) } },
        };
      }
    } catch (e) { /* ignore */ }
  },
  save() {
    try {
      const snap = { ...this.state };
      TRANSIENT_KEYS.forEach((k) => delete snap[k]);
      localStorage.setItem(LS_KEY, JSON.stringify(snap));
    } catch (e) { /* ignore */ }
  },
  set(next) { this.state = { ...this.state, ...next }; this.save(); this.emit(); },
  emit() { this.listeners.forEach((l) => l()); },

  /* ——— всплывающее уведомление с необязательным действием ——— */
  _toastTimer: null,
  notify(msg, action) {
    clearTimeout(this._toastTimer);
    const toast = { id: uid("t"), msg, action: action || null };
    this.set({ toast });
    this._toastTimer = setTimeout(() => {
      if (this.state.toast && this.state.toast.id === toast.id) this.set({ toast: null });
    }, 6000);
  },
  dismissToast() { clearTimeout(this._toastTimer); this.set({ toast: null }); },

  /* ——— импорт ——— */
  importData() {
    const srcFor = (r) => {
      if (r.kind === "synth") return "gen";
      if (["приложение", "интерфейс", "сайт", "оплата"].includes(r.obj)) return "app";
      if (["поддержка"].includes(r.obj)) return "social";
      return "web";
    };
    const rows = PREPARED.map((r) => ({
      id: uid("d"),
      t: r.t,
      s: r.s,
      obj: r.obj || "",
      ot: r.ot || "",
      kind: r.kind,
      src: srcFor(r),
      reviewed: !!r.reviewed,
      v: r.v || "—",
      comment: "",
      dup: !!r.dup,
    }));
    this.set({ imported: true, datasetSource: "import", rows, annId: rows[0] ? rows[0].id : null });
  },
  /* имитация загрузки: файл «читается» с прогрессом, затем подставляются заготовленные строки */
  _importTimer: null,
  startImport(after) {
    if (this.state.importing) return;
    const phases = [
      { at: 0, label: "Чтение файла reviews_q2.csv…" },
      { at: 40, label: "Сопоставление колонок…" },
      { at: 72, label: "Проверка строк и меток…" },
    ];
    let pct = 0;
    this.set({ importing: { pct: 0, label: phases[0].label } });
    this._importTimer = setInterval(() => {
      pct += 7 + Math.random() * 9;
      if (pct >= 100) {
        clearInterval(this._importTimer);
        this.importData();
        this.set({ importing: null });
        this.notify(`Импортировано ${fmt(PREPARED.length)} строк из reviews_q2.csv`);
        if (after) after();
      } else {
        const phase = phases.filter((p) => pct >= p.at).pop();
        this.set({ importing: { pct: Math.round(pct), label: phase.label } });
      }
    }, 110);
  },
  createTemplateData() {
    this.set({
      imported: true,
      datasetSource: "template",
      rows: [],
      generated: null,
      annId: null,
    });
  },

  /* ——— правки строк датасета ——— */
  updateRow(id, patch) {
    this.set({ rows: this.state.rows.map((r) => (r.id === id ? { ...r, ...patch } : r)) });
  },
  /* удаление с возможностью отмены: вырезанные строки и их позиции держим до следующего удаления */
  _lastRemoved: null,
  removeRows(ids) {
    const set = new Set(ids);
    const removed = [];
    this.state.rows.forEach((r, i) => { if (set.has(r.id)) removed.push([i, r]); });
    if (!removed.length) return;
    this._lastRemoved = removed;
    this.set({ rows: this.state.rows.filter((r) => !set.has(r.id)) });
    this.notify(
      removed.length === 1 ? "Строка удалена из датасета" : `Удалено строк: ${removed.length}`,
      { label: "Отменить", run: () => this.undoRemove() }
    );
  },
  undoRemove() {
    const removed = this._lastRemoved || [];
    if (!removed.length) return;
    const rows = [...this.state.rows];
    removed.forEach(([i, r]) => rows.splice(Math.min(i, rows.length), 0, r));
    this._lastRemoved = null;
    this.set({ rows, toast: null });
  },
  setReviewed(ids, val) {
    const set = new Set(ids);
    this.set({ rows: this.state.rows.map((r) => (set.has(r.id) ? { ...r, reviewed: val } : r)) });
  },
  clearFresh() {
    this.set({ rows: this.state.rows.filter((r) => !r.fresh) });
  },
  setAnn(id) { this.set({ annId: id }); },
  annNeighbor(dir) {
    const rows = this.state.rows;
    const i = rows.findIndex((r) => r.id === this.state.annId);
    const ni = Math.min(rows.length - 1, Math.max(0, i + dir));
    if (rows[ni]) this.set({ annId: rows[ni].id });
  },

  /* ——— параметры генерации ——— */
  setParams(patch) { this.set({ params: { ...this.state.params, ...patch } }); },
  setCount(cls, n) {
    const counts = { ...this.state.params.counts, [cls]: Math.max(0, n | 0) };
    this.setParams({ counts });
  },
  toggleArr(key, val) {
    const arr = this.state.params[key] || [];
    const next = arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val];
    this.setParams({ [key]: next });
  },
  removeCustom(val) { this.setParams({ custom: this.state.params.custom.filter((x) => x !== val) }); },
  addCustom(val) { if (val && val.trim()) this.setParams({ custom: [...this.state.params.custom, val.trim()] }); },
  // добавить свой вариант в блок (стиль/тема — multi; контекст — single)
  addOption(extraKey, selKey, val, multi) {
    val = (val || "").trim(); if (!val) return;
    const extra = this.state.params[extraKey] || [];
    const nextExtra = extra.includes(val) ? extra : [...extra, val];
    if (multi) {
      const sel = this.state.params[selKey] || [];
      this.setParams({ [extraKey]: nextExtra, [selKey]: sel.includes(val) ? sel : [...sel, val] });
    } else {
      this.setParams({ [extraKey]: nextExtra, [selKey]: val });
    }
  },
  importParams() {
    this.setParams({
      name: "Импорт: отзывы поддержки",
      counts: { positive: 4, negative: 8, neutral: 4 },
      styles: ["короткое сообщение", "отзыв"],
      formality: "n",
      themes: ["поддержка", "оплата"],
      context: "федеральный",
      fewshot: "proj",
      custom: ["длина: до 280 символов", "без эмодзи", "выделять объект оценки"],
      manual: false,
      manualText: null,
    });
  },
  savePrompt() {
    const versions = this.state.promptVersions || [];
    const n = versions.length + 1;
    const entered = (this.state.params.name || "").trim();
    const name = entered || `Промпт ${String(n).padStart(3, "0")}`;
    const version = {
      id: uid("prompt"),
      name,
      revision: `v${n}`,
      text: promptPreview(),
    };
    this.set({
      params: { ...this.state.params, name },
      promptVersions: [...versions, version],
      activePromptVersion: version,
    });
    return version;
  },

  /* ——— генерация партии из параметров ——— */
  /* собрать партию из пулов — подстановка заготовленных текстов */
  buildBatch(version) {
    const p = this.state.params;
    const styles = p.styles.length ? p.styles : ["короткое сообщение"];
    const batch = [];
    ["positive", "negative", "neutral"].forEach((s) => {
      const pool = GEN_POOL[s];
      // приоритет примерам, тема которых выбрана в параметрах
      const ranked = [...pool].sort((a, b) => {
        const am = p.themes.includes(a.th) ? 0 : 1;
        const bm = p.themes.includes(b.th) ? 0 : 1;
        return am - bm;
      });
      const n = p.counts[s] || 0;
      for (let i = 0; i < n; i++) {
        const item = ranked[i % ranked.length];
        batch.push({
          id: uid("g"),
          t: item.t,
          s,
          th: item.th,
          st: styles[batch.length % styles.length],
          v: `${version.name} · ${version.revision}`,
          status: "check",
          reviewed: false,
        });
      }
    });
    return batch;
  },
  /* имитация работы модели: партия «приходит» по одному примеру */
  _genTimer: null,
  startGeneration() {
    if (!this.state.imported || this.state.generating) return false;
    const version = this.savePrompt();
    const batch = this.buildBatch(version);
    if (!batch.length) return false;
    clearInterval(this._genTimer);
    this.set({ generated: [], generating: { done: 0, total: batch.length } });
    let i = 0;
    this._genTimer = setInterval(() => {
      i++;
      if (i >= batch.length) {
        clearInterval(this._genTimer);
        this.set({ generated: batch, generating: null });
        this.notify(`Сгенерировано ${fmt(batch.length)} примеров — партия готова к проверке`);
      } else {
        this.set({ generated: batch.slice(0, i), generating: { done: i, total: batch.length } });
      }
    }, 160);
    return true;
  },
  setStatus(id, status) {
    const g = (this.state.generated || []).map((x) => {
      if (x.id !== id) return x;
      const nextStatus = x.status === status ? "check" : status;
      return { ...x, status: nextStatus, reviewed: nextStatus === "accepted" };
    });
    this.set({ generated: g });
  },
  updateGen(id, patch) {
    const g = (this.state.generated || []).map((x) => (x.id === id ? { ...x, ...patch } : x));
    this.set({ generated: g });
  },
  acceptAll() {
    const g = (this.state.generated || []).map((x) =>
      x.status === "rejected" ? x : { ...x, status: "accepted", reviewed: true });
    this.set({ generated: g });
  },
  commitAccepted() {
    const accepted = (this.state.generated || []).filter((x) => x.status === "accepted");
    const fresh = accepted.map((a) => ({
      id: a.id, t: a.t, s: a.s, obj: a.th === "—" ? "" : a.th, ot: "продукт",
      kind: "synth", src: "gen", reviewed: true, v: a.v, comment: "", dup: false, fresh: true,
    }));
    // принятые уходят в датасет, в партии помечаем как зафиксированные
    const g = (this.state.generated || []).map((x) => (x.status === "accepted" ? { ...x, status: "committed" } : x));
    this.set({ rows: [...fresh, ...this.state.rows], generated: g });
    return fresh.length;
  },

  /* ——— экспорт ——— */
  setExport(patch) { this.set({ exp: { ...this.state.exp, ...patch } }); },
  setExportMeta(key, val) { this.set({ exp: { ...this.state.exp, meta: { ...this.state.exp.meta, [key]: val } } }); },

  reset() {
    clearInterval(this._genTimer);
    clearInterval(this._importTimer);
    clearTimeout(this._toastTimer);
    this._lastRemoved = null;
    this.set({
      imported: false,
      datasetSource: null,
      rows: [],
      generated: null,
      annId: null,
      params: PARAMS_DEFAULT,
      promptVersions: [],
      activePromptVersion: null,
      exp: EXPORT_DEFAULT,
      toast: null,
      importing: null,
      generating: null,
    });
  },
};
Store.load();

/* хук подписки */
function useStore() {
  const [, force] = React.useState(0);
  React.useEffect(() => {
    const l = () => force((n) => n + 1);
    Store.listeners.add(l);
    return () => Store.listeners.delete(l);
  }, []);
  return Store;
}

/* ===================================================================
   Производные значения
   =================================================================== */
const fmt = (n) => Number(n).toLocaleString("ru-RU");
const words = (t) => (t || "").trim().split(/\s+/).filter(Boolean).length;
const isShort = (r) => words(r.t) < 3;

function datasetRows() { return Store.state.rows; }

function datasetTotals() {
  const rows = Store.state.rows;
  const cls = { positive: 0, negative: 0, neutral: 0 };
  let real = 0, synth = 0, reviewed = 0, added = 0;
  rows.forEach((r) => {
    if (r.s && cls[r.s] != null) cls[r.s]++;
    if (r.kind === "synth") synth++; else real++;
    if (r.reviewed) reviewed++;
    if (r.fresh) added++;
  });
  return { total: rows.length, real, synth, reviewed, unreviewed: rows.length - reviewed, added, cls };
}

/* проблемы — считаются от живых строк */
function problems() {
  const rows = Store.state.rows;
  const missing = rows.filter((r) => !r.s);
  const dups = rows.filter((r) => r.dup);
  const short = rows.filter((r) => isShort(r));
  const tot = rows.length || 1;
  const negShare = Math.round((rows.filter((r) => r.s === "negative").length / tot) * 100);
  return { missing, dups, short, negShare };
}

/* фильтрация строк таблицы по активным условиям */
function filterRows(rows, f) {
  return rows.filter((r) => {
    if (f.q && !r.t.toLowerCase().includes(f.q.toLowerCase())) return false;
    if (f.cls && f.cls !== "all" && r.s !== f.cls) return false;
    if (f.src && f.src !== "all" && r.src !== f.src) return false;
    if (f.kind && f.kind !== "all" && r.kind !== f.kind) return false;
    if (f.prompt && f.prompt !== "all" && (r.v || "—") !== f.prompt) return false;
    if (f.status === "reviewed" && !r.reviewed) return false;
    if (f.status === "unreviewed" && r.reviewed) return false;
    if (f.problem === "Пропущенная метка" && r.s) return false;
    if (f.problem === "Возможные повторы" && !r.dup) return false;
    if (f.problem === "Короткие тексты" && !isShort(r)) return false;
    if (f.problem === "Класс negative" && r.s !== "negative") return false;
    return true;
  });
}

function genStats() {
  const g = Store.state.generated || [];
  const byClass = { positive: 0, negative: 0, neutral: 0 };
  g.forEach((x) => { if (byClass[x.s] != null) byClass[x.s]++; });
  return {
    has: Store.state.generated !== null,
    total: g.length,
    accepted: g.filter((x) => x.status === "accepted").length,
    committed: g.filter((x) => x.status === "committed").length,
    rejected: g.filter((x) => x.status === "rejected").length,
    check: g.filter((x) => x.status === "check").length,
    short: g.filter((x) => isShort(x)).length,
    cls: byClass,
  };
}

/* состав экспорта по опциям */
function exportPlan() {
  const { composition, onlyConfirmed } = Store.state.exp;
  let rows = Store.state.rows;
  if (composition === "real") rows = rows.filter((r) => r.kind === "real");
  else if (composition === "synth") rows = rows.filter((r) => r.kind === "synth");
  if (onlyConfirmed) rows = rows.filter((r) => r.reviewed);
  return rows;
}

/* собрать промпт из параметров (или вернуть ручной текст) */
function promptPreview() {
  const p = Store.state.params;
  if (p.manual && p.manualText != null) return p.manualText;
  const themes = p.themes.length ? p.themes.join(", ") : "любая тема";
  const styles = p.styles.length ? p.styles.join(", ") : "свободный";
  const ctx = p.context;
  const reqs = p.custom.length ? p.custom.join("; ") : "—";
  const fs = { no: "без примеров", prep: "подготовленные примеры", proj: "few-shot из проекта" }[p.fewshot];
  return (
`Сгенерируй {count} отзывов с тональностью «{class}» о теме «${themes}» ` +
`в стиле «${styles}», ${FORMALITY[p.formality]} формальность, ${ctx} контекст.\n\n` +
`Требования: ${reqs}.\n\n` +
`Примеры (${fs}):\n— «…»\n— «…»`
  );
}

Object.assign(window, {
  PREPARED, GEN_POOL, PARAMS_DEFAULT, STYLE_OPTS, THEME_OPTS, CONTEXT_OPTS, FORMALITY,
  Store, useStore, fmt, words, isShort,
  datasetRows, datasetTotals, problems, filterRows, genStats, exportPlan, promptPreview,
});
