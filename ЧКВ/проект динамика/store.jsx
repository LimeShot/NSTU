/* store.jsx - единое сохраняемое состояние динамического прототипа */

const BASE = {
  total: 4820,
  real: 3100,
  synth: 1720,
  reviewed: 2540,
  cls: { positive: 2100, negative: 1180, neutral: 1540 },
};

const DATASET_BASE = [
  { id: "d-01", t: "Доставка пришла на день раньше, упаковано отлично", s: "positive", object: "доставка", objectType: "продукт", kind: "real", ok: true, v: "—", comment: "" },
  { id: "d-02", t: "Приложение постоянно вылетает при оплате картой", s: "negative", object: "приложение", objectType: "продукт", kind: "real", ok: true, v: "—", comment: "" },
  { id: "d-03", t: "Сервис работает стабильно, в целом нейтральное впечатление", s: "neutral", object: "сервис", objectType: "организация", kind: "synth", ok: false, v: "v3", comment: "" },
  { id: "d-04", t: "Очень довольна поддержкой, ответили за минуту!", s: "positive", object: "поддержка", objectType: "организация", kind: "synth", ok: false, v: "v3", comment: "" },
  { id: "d-05", t: "Качество упало по сравнению с прошлым годом", s: "negative", object: "качество", objectType: "продукт", kind: "real", ok: true, v: "—", comment: "" },
  { id: "d-06", t: "Нормальный продукт за свои деньги, без восторга", s: "neutral", object: "продукт", objectType: "продукт", kind: "synth", ok: true, v: "v2", comment: "" },
];

const GEN_PLAN = { positive: 3, negative: 6, neutral: 3 };
const DEFAULT_GENERATION_CONFIG = {
  name: "Балансировка negative · отзывы",
  counts: { ...GEN_PLAN },
  styles: ["короткое", "новостной"],
  formality: "neutral",
  topics: ["доставка", "оплата"],
  contexts: ["федеральный"],
  fewShot: "project",
  parameters: ["длина: 1-3 предложения", "без эмодзи", "упоминать объект оценки"],
  promptMode: "auto",
  manualPrompt: "",
};

const GEN_BATCH = [
  { t: "Оплата картой второй день не проходит — теряю время на ровном месте.", s: "negative", th: "оплата", st: "короткое" },
  { t: "Деньги списали дважды, а заказ так и не оформился — поддержка молчит.", s: "negative", th: "оплата", st: "отзыв" },
  { t: "Курьер опоздал на три часа и даже не предупредил о задержке.", s: "negative", th: "доставка", st: "отзыв" },
  { t: "За полгода это уже второй бракованный заказ — качество явно просело.", s: "negative", th: "качество", st: "развёрнутая" },
  { t: "Дозвониться в поддержку невозможно — бот гоняет по кругу.", s: "negative", th: "поддержка", st: "короткое" },
  { t: "Приложение зависает на этапе оплаты, приходится начинать всё заново.", s: "negative", th: "оплата", st: "новостной" },
  { t: "Поддержка ответила мгновенно и решила вопрос с возвратом за пару минут.", s: "positive", th: "поддержка", st: "отзыв" },
  { t: "Доставка стала заметно быстрее после обновления логистики в регионе.", s: "positive", th: "доставка", st: "новостной" },
  { t: "Оплата прошла с первого раза, чек сразу пришёл на почту — удобно.", s: "positive", th: "оплата", st: "короткое" },
  { t: "Сервис работает как обычно, особых изменений не заметил.", s: "neutral", th: "сервис", st: "короткое" },
  { t: "Цена средняя по рынку, набор функций стандартный.", s: "neutral", th: "качество", st: "развёрнутая" },
  { t: "Сервис.", s: "neutral", th: "сервис", st: "короткое" },
];

const LS_KEY = "tonlab_store_v2";
const initialState = () => ({
  generated: null,
  committed: [],
  imported: [],
  edits: {},
  deletedIds: [],
  generationConfig: { ...DEFAULT_GENERATION_CONFIG, counts: { ...GEN_PLAN } },
  savedConfigs: [],
  activeRecordId: "d-01",
  history: [],
});

const Store = {
  state: initialState(),
  listeners: new Set(),

  load() {
    try {
      const raw = localStorage.getItem(LS_KEY);
      if (raw) this.state = { ...initialState(), ...JSON.parse(raw) };
    } catch (e) { /* localStorage может быть запрещён в приватном режиме */ }
  },
  save() {
    try { localStorage.setItem(LS_KEY, JSON.stringify(this.state)); } catch (e) { /* ignore */ }
  },
  set(next) {
    this.state = { ...this.state, ...next };
    this.save();
    this.emit();
  },
  emit() { this.listeners.forEach((listener) => listener()); },
  log(action, id, details = "") {
    return [{ at: new Date().toISOString(), action, id, details }, ...this.state.history].slice(0, 30);
  },

  importRows(rows, fileName = "dataset") {
    const stamp = Date.now();
    const normalized = rows.map((row, index) => ({
      id: `i-${stamp}-${index + 1}`,
      t: String(row.t || "").trim(),
      s: normalizeSentiment(row.s),
      object: String(row.object || "—"),
      objectType: String(row.objectType || "—"),
      kind: row.kind === "synth" ? "synth" : "real",
      ok: Boolean(row.ok),
      v: row.v || (row.kind === "synth" ? "import" : "—"),
      comment: row.comment || "",
      source: fileName,
      meta: row.meta || {},
    })).filter((row) => row.t);
    this.set({
      imported: [...this.state.imported, ...normalized],
      activeRecordId: normalized[0]?.id || this.state.activeRecordId,
      history: this.log("Импорт", normalized[0]?.id || "", `${fileName}: ${normalized.length} строк`),
    });
    return normalized.length;
  },

  generate(config = this.state.generationConfig) {
    const cfg = sanitizeGenerationConfig(config);
    const generated = [];
    ["positive", "negative", "neutral"].forEach((sentiment) => {
      const source = GEN_BATCH.filter((item) => item.s === sentiment);
      const count = cfg.counts[sentiment];
      for (let i = 0; i < count; i += 1) {
        const base = source[i % source.length];
        const topic = cfg.topics[i % cfg.topics.length] || base.th;
        const style = cfg.styles[i % cfg.styles.length] || base.st;
        generated.push({
          ...base,
          id: `g-${Date.now()}-${sentiment}-${i}`,
          th: topic,
          st: style,
          context: cfg.contexts[i % cfg.contexts.length] || "без контекста",
          v: cfg.promptMode === "manual" ? "v4" : "v3",
          status: "check",
        });
      }
    });
    this.set({ generated, generationConfig: cfg, history: this.log("Генерация", "", `${generated.length} примеров`) });
  },
  setStatus(id, status) {
    this.set({ generated: (this.state.generated || []).map((row) =>
      row.id === id ? { ...row, status: row.status === status ? "check" : status } : row) });
  },
  updateGenerated(id, patch) {
    this.set({ generated: (this.state.generated || []).map((row) => row.id === id ? { ...row, ...patch } : row) });
  },
  acceptAll(ids = null) {
    const allowed = ids ? new Set(ids) : null;
    this.set({ generated: (this.state.generated || []).map((row) =>
      !allowed || allowed.has(row.id) ? { ...row, status: "accepted" } : row) });
  },
  commitAccepted() {
    const accepted = (this.state.generated || []).filter((row) => row.status === "accepted");
    const fresh = accepted
      .filter((row) => !this.state.committed.some((saved) => saved.id === row.id))
      .map((row) => ({
        id: row.id, t: row.t, s: row.s, object: row.th, objectType: "другое",
        kind: "synth", ok: true, v: row.v, comment: "", fresh: true,
        meta: { style: row.st, context: row.context },
      }));
    this.set({
      committed: [...this.state.committed, ...fresh],
      history: this.log("Добавление синтетики", fresh[0]?.id || "", `${fresh.length} строк`),
    });
    return fresh.length;
  },

  setActiveRecord(id) { this.set({ activeRecordId: id }); },
  updateRecord(id, patch) {
    const imported = this.state.imported.map((row) => row.id === id ? { ...row, ...patch } : row);
    const committed = this.state.committed.map((row) => row.id === id ? { ...row, ...patch } : row);
    const isBase = DATASET_BASE.some((row) => row.id === id);
    this.set({
      imported,
      committed,
      edits: isBase ? { ...this.state.edits, [id]: { ...(this.state.edits[id] || {}), ...patch } } : this.state.edits,
      history: this.log("Изменение записи", id, Object.keys(patch).join(", ")),
    });
  },
  deleteRecords(ids) {
    const set = new Set(ids);
    this.set({
      imported: this.state.imported.filter((row) => !set.has(row.id)),
      committed: this.state.committed.filter((row) => !set.has(row.id)),
      deletedIds: [...new Set([...this.state.deletedIds, ...ids.filter((id) => DATASET_BASE.some((row) => row.id === id))])],
      activeRecordId: datasetRows().find((row) => !set.has(row.id))?.id || null,
      history: this.log("Удаление", ids[0] || "", `${ids.length} строк`),
    });
  },
  verifyRecords(ids, ok) {
    ids.forEach((id) => this.updateRecord(id, { ok }));
  },
  saveGenerationConfig(config) {
    const cfg = sanitizeGenerationConfig(config);
    const saved = [{ ...cfg, savedAt: new Date().toISOString() }, ...this.state.savedConfigs.filter((item) => item.name !== cfg.name)].slice(0, 8);
    this.set({ generationConfig: cfg, savedConfigs: saved, history: this.log("Сохранение параметров", "", cfg.name) });
  },
  reset() {
    this.state = initialState();
    this.save();
    this.emit();
  },
};
Store.load();

function useStore() {
  const [, force] = React.useState(0);
  React.useEffect(() => {
    const listener = () => force((value) => value + 1);
    Store.listeners.add(listener);
    return () => Store.listeners.delete(listener);
  }, []);
  return Store;
}

const fmt = (number) => Number(number).toLocaleString("ru-RU");
const normalizeSentiment = (value) => {
  const v = String(value || "").trim().toLowerCase();
  const aliases = { pos: "positive", "1": "positive", neg: "negative", "-1": "negative", neu: "neutral", "0": "neutral", mixed: "neutral" };
  return ["positive", "negative", "neutral"].includes(v) ? v : (aliases[v] || "neutral");
};

function sanitizeGenerationConfig(config) {
  const safe = { ...DEFAULT_GENERATION_CONFIG, ...config };
  safe.counts = Object.fromEntries(["positive", "negative", "neutral"].map((key) => [key, Math.max(0, Math.min(100, Number(safe.counts?.[key]) || 0))]));
  safe.styles = safe.styles?.length ? safe.styles : ["короткое"];
  safe.topics = safe.topics?.length ? safe.topics : ["сервис"];
  safe.contexts = safe.contexts?.length ? safe.contexts : ["без контекста"];
  safe.parameters = safe.parameters || [];
  return safe;
}

function datasetRows() {
  const deleted = new Set(Store.state.deletedIds);
  const base = DATASET_BASE.filter((row) => !deleted.has(row.id)).map((row) => ({ ...row, ...(Store.state.edits[row.id] || {}) }));
  return [...Store.state.committed, ...Store.state.imported, ...base];
}

function datasetTotals() {
  const rowsAdded = [...Store.state.committed, ...Store.state.imported];
  const deletedBase = Store.state.deletedIds.length;
  const classDelta = { positive: 0, negative: 0, neutral: 0 };
  rowsAdded.forEach((row) => { classDelta[row.s] = (classDelta[row.s] || 0) + 1; });
  DATASET_BASE.forEach((row) => {
    const edited = Store.state.edits[row.id];
    if (edited?.s && edited.s !== row.s && !Store.state.deletedIds.includes(row.id)) {
      classDelta[row.s] -= 1;
      classDelta[edited.s] = (classDelta[edited.s] || 0) + 1;
    }
  });
  Store.state.deletedIds.forEach((id) => {
    const row = DATASET_BASE.find((item) => item.id === id);
    if (row) classDelta[row.s] -= 1;
  });
  const reviewedDelta = rowsAdded.filter((row) => row.ok).length -
    Store.state.deletedIds.filter((id) => DATASET_BASE.find((row) => row.id === id)?.ok).length +
    DATASET_BASE.filter((row) => {
      const edited = Store.state.edits[row.id];
      return edited && typeof edited.ok === "boolean" && edited.ok !== row.ok && !Store.state.deletedIds.includes(row.id);
    }).reduce((sum, row) => sum + (Store.state.edits[row.id].ok ? 1 : -1), 0);
  return {
    total: BASE.total + rowsAdded.length - deletedBase,
    real: BASE.real + Store.state.imported.filter((row) => row.kind === "real").length -
      Store.state.deletedIds.filter((id) => DATASET_BASE.find((row) => row.id === id)?.kind === "real").length,
    synth: BASE.synth + Store.state.committed.length + Store.state.imported.filter((row) => row.kind === "synth").length -
      Store.state.deletedIds.filter((id) => DATASET_BASE.find((row) => row.id === id)?.kind === "synth").length,
    reviewed: BASE.reviewed + reviewedDelta,
    added: rowsAdded.length,
    cls: {
      positive: BASE.cls.positive + classDelta.positive,
      negative: BASE.cls.negative + classDelta.negative,
      neutral: BASE.cls.neutral + classDelta.neutral,
    },
  };
}

function genStats(rows = Store.state.generated || []) {
  const byClass = { positive: 0, negative: 0, neutral: 0 };
  rows.forEach((row) => { byClass[row.s] = (byClass[row.s] || 0) + 1; });
  return {
    has: Store.state.generated !== null,
    total: rows.length,
    accepted: rows.filter((row) => row.status === "accepted").length,
    rejected: rows.filter((row) => row.status === "rejected").length,
    check: rows.filter((row) => row.status === "check").length,
    short: rows.filter((row) => row.t.trim().split(/\s+/).length < 3).length,
    cls: byClass,
  };
}

function getRecord(id) {
  return datasetRows().find((row) => row.id === id) || datasetRows()[0] || null;
}

function downloadRows(rows, format = "jsonl", fileName = "tonlab-dataset", includeMeta = true) {
  const prepared = rows.map((row) => {
    const item = {
      id: row.id,
      text: row.t,
      sentiment: row.s,
      object: row.object || row.th || "—",
      object_type: row.objectType || "—",
      source_type: row.kind,
      verified: Boolean(row.ok),
    };
    if (includeMeta) {
      const flags = typeof includeMeta === "object" ? includeMeta : { prompt: true, history: true, status: true };
      const metadata = {};
      if (flags.prompt) Object.assign(metadata, row.meta || {}, { prompt_version: row.v });
      if (flags.history) metadata.annotation_comment = row.comment || "";
      if (flags.status) metadata.review_status = row.ok ? "verified" : "unverified";
      if (Object.keys(metadata).length) item.metadata = metadata;
    }
    return item;
  });
  let body;
  let mime;
  if (format === "csv") {
    const headers = ["id", "text", "sentiment", "object", "object_type", "source_type", "verified", "metadata"];
    const escape = (value) => `"${String(value ?? "").replace(/"/g, '""')}"`;
    body = [headers.join(","), ...prepared.map((row) => headers.map((key) => escape(key === "metadata" ? JSON.stringify(row.metadata || {}) : row[key])).join(","))].join("\n");
    mime = "text/csv;charset=utf-8";
  } else if (format === "json") {
    body = JSON.stringify(prepared, null, 2);
    mime = "application/json;charset=utf-8";
  } else {
    body = prepared.map((row) => JSON.stringify(row)).join("\n");
    mime = "application/x-ndjson;charset=utf-8";
  }
  const blob = new Blob([body], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${fileName}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return prepared.length;
}

Object.assign(window, {
  BASE, DATASET_BASE, GEN_BATCH, GEN_PLAN, DEFAULT_GENERATION_CONFIG,
  Store, useStore, fmt, datasetTotals, datasetRows, genStats, getRecord,
  normalizeSentiment, sanitizeGenerationConfig, downloadRows,
});
