/* screens1.jsx — Окна 1-4 */

/* пустое состояние «датасет не загружен» */
function NotImported({ go }) {
  return (
    <Box flat tint>
      <div className="col center" style={{ gap: 14, padding: "44px 0", textAlign: "center" }}>
        <div style={{ fontSize: 17, fontWeight: 600 }}>Сначала создайте набор данных</div>
        <p className="faint" style={{ maxWidth: 440, margin: 0 }}>
          Генерация и изменение данных недоступны, пока в проекте нет
          шаблонного или импортированного набора.
        </p>
        <Btn variant="primary" onClick={() => go("import")}>Создать или импортировать набор</Btn>
      </div>
    </Box>
  );
}

/* ===== Окно 1. Обзор проекта / панель состояния датасета ===== */
const FLOW_STEPS = [
  { id: "import", n: "1", name: "Импорт" },
  { id: "table", n: "2", name: "Датасет" },
  { id: "annotate", n: "3", name: "Ручная разметка" },
  { id: "generate", n: "4", name: "Генерация" },
  { id: "review", n: "5", name: "Проверка синтетики" },
  { id: "export", n: "6", name: "Качество и экспорт" },
];
function ScreenOverview({ go }) {
  const store = useStore();
  const imported = store.state.imported;
  const tot = datasetTotals();
  const pr = problems();
  const [chart, setChart] = React.useState("bars");
  const openProblem = (label) => { window.__problemFilter = label; go("table"); };
  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · ОБЗОР"
        title={imported ? "Обзор проекта" : "Новый проект"}
        sub={imported ? "Общее состояние датасета и подсказка по следующему шагу." : "Создайте пустой набор или импортируйте данные, чтобы начать работу."}
        actions={<><Btn variant="" onClick={() => go("import")}>Создать или импортировать</Btn><Btn variant="primary" disabled={!imported} title={!imported ? "Сначала создайте или импортируйте набор данных" : ""} onClick={() => go("generate")}>Настроить генерацию</Btn></>}
      />

      {!imported ? (
        <NotImported go={go} />
      ) : (
        <>
          <Box label="Основной сценарий" hint="нажмите шаг, чтобы перейти" style={{ marginBottom: "var(--gap)" }}>
            <div className="flow">
              {FLOW_STEPS.map((s, i) => (
                <React.Fragment key={s.id}>
                  <div className="flow-node" onClick={() => go(s.id)}>
                    <span className="step">Шаг {s.n}</span>
                    <span className="name">{s.name}</span>
                  </div>
                  {i < FLOW_STEPS.length - 1 && <span className="flow-arrow">→</span>}
                </React.Fragment>
              ))}
            </div>
          </Box>

          {/* сводка */}
          <div className="cols-4" style={{ marginBottom: "var(--gap)" }}>
            <Box><Stat num={fmt(tot.total)} label="всего примеров" /></Box>
            <Box><Stat num={fmt(tot.real)} label="реальные" /></Box>
            <Box><Stat num={fmt(tot.synth)} label="синтетические" /></Box>
            <Box><Stat num={`${fmt(tot.reviewed)} / ${fmt(tot.unreviewed)}`} label="проверено / не проверено" /></Box>
          </div>

          <div className="sidebar-2">
            <div className="col">
              <Box label="Распределение по классам" hint="positive · negative · neutral">
                {chart === "bars" ? (
                  <div className="barset">
                    <Bar label="Positive" value={tot.cls.positive} max={tot.total || 1} tone="pos" count={fmt(tot.cls.positive)} />
                    <Bar label="Negative" value={tot.cls.negative} max={tot.total || 1} tone="neg" count={fmt(tot.cls.negative)} />
                    <Bar label="Neutral" value={tot.cls.neutral} max={tot.total || 1} tone="neu" count={fmt(tot.cls.neutral)} />
                  </div>
                ) : (
                  <Donut data={[
                    { label: "Positive", value: tot.cls.positive, tone: "pos" },
                    { label: "Negative", value: tot.cls.negative, tone: "neg" },
                    { label: "Neutral", value: tot.cls.neutral, tone: "neu" },
                  ]} />
                )}
                <div className="row between center" style={{ marginTop: 14 }}>
                  <Seg options={[{ v: "bars", l: "Столбцы" }, { v: "donut", l: "Кольцо" }]} value={chart} onChange={setChart} />
                  <span className="faint" style={{ fontSize: 11.5 }}>без метки: {fmt(tot.total - tot.cls.positive - tot.cls.negative - tot.cls.neutral)}</span>
                </div>
              </Box>

              <Box label="Тип задачи">
                <div className="row wrap center">
                  <span style={{ fontWeight: 600 }}>Анализ тональности текста</span>
                  <span className="faint">3 класса · разметка по объекту: вкл.</span>
                </div>
              </Box>
            </div>

            <Box label="Предупреждения" hint="нажмите, чтобы открыть строки">
              <div className="col" style={{ gap: 10 }}>
                {pr.missing.length > 0 && (
                  <div className="alert warn click" onClick={() => openProblem("Пропущенная метка")}>
                    <span className="ic">▲</span>
                    <div>Пропущена метка — <b>{fmt(pr.missing.length)} {pr.missing.length === 1 ? "строка" : "строк"}</b></div>
                    <span className="go">Показать →</span>
                  </div>
                )}
                {pr.dups.length > 0 && (
                  <div className="alert warn click" onClick={() => openProblem("Возможные повторы")}>
                    <span className="ic">▲</span>
                    <div>Возможные повторы текста — <b>{fmt(pr.dups.length)}</b></div>
                    <span className="go">Показать →</span>
                  </div>
                )}
                {pr.short.length > 0 && (
                  <div className="alert warn click" onClick={() => openProblem("Короткие тексты")}>
                    <span className="ic">▲</span>
                    <div>Слишком короткие тексты — <b>{fmt(pr.short.length)}</b></div>
                    <span className="go">Показать →</span>
                  </div>
                )}
                <div className="alert click" onClick={() => openProblem("Класс negative")}>
                  <span className="ic">●</span>
                  <div>Доля класса negative ≈ <b>{pr.negShare}%</b></div>
                  <span className="go">Показать →</span>
                </div>
              </div>
            </Box>
          </div>

          {/* быстрые действия */}
          <Box label="Быстрые действия" style={{ marginTop: "var(--gap)" }} tint>
            <div className="row wrap">
              <Btn onClick={() => go("import")}>↥ Загрузить датасет</Btn>
              <Btn onClick={() => go("table")}>▦ Открыть датасет</Btn>
              <Btn onClick={() => go("generate")}>⚙ Настроить генерацию</Btn>
              <Btn onClick={() => go("review")}>✓ Проверить синтетику</Btn>
              <Btn onClick={() => go("export")}>⤓ Экспортировать</Btn>
            </div>
          </Box>
        </>
      )}
    </div>
  );
}

/* ===== Окно 2. Импорт датасета и сопоставление полей ===== */
const SYS_FIELDS = [
  { key: "text", ru: "Текст", req: true, def: "review_text" },
  { key: "sentiment", ru: "Метка тональности", req: true, def: "sentiment" },
  { key: "object", ru: "Объект оценки", req: true, def: "object" },
  { key: "object_type", ru: "Тип объекта", def: "object_type" },
  { key: "meta", ru: "Метаданные", def: "meta_json" },
  { key: "reviewed", ru: "Статус проверки", def: "reviewed" },
  { key: "kind", ru: "Происхождение данных", def: "is_synthetic" },
  { key: "author", ru: "Автор / пользователь", def: "user_id" },
  { key: "created_at", ru: "Дата создания", def: "created_at" },
];
const MAIN_FIELD_KEYS = ["text", "sentiment", "object", "object_type"];
const FILE_COLS = [
  "review_text", "sentiment", "object", "object_type", "meta_json",
  "reviewed", "is_synthetic", "user_id", "created_at",
];

function ScreenImport({ go }) {
  const store = useStore();
  const imported = store.state.imported;
  const [picked, setPicked] = React.useState(imported && store.state.datasetSource === "import");
  // сопоставление: ключ поля системы → колонка файла (или "" — не задано)
  const [map, setMap] = React.useState(() => {
    const m = {}; SYS_FIELDS.forEach((f) => { m[f.key] = f.def; }); return m;
  });
  const setField = (key, col) => setMap((m) => ({ ...m, [key]: col }));

  // незаполненные обязательные сопоставления + дубли назначений
  const unmappedReq = SYS_FIELDS.filter((f) => f.req && !map[f.key]);
  const used = {};
  SYS_FIELDS.forEach((f) => { if (map[f.key]) used[map[f.key]] = (used[map[f.key]] || 0) + 1; });
  const conflicts = Object.keys(used).filter((c) => used[c] > 1);
  const canImport = unmappedReq.length === 0 && conflicts.length === 0;

  const importing = store.state.importing;
  const doImport = () => { if (canImport && !importing) store.startImport(() => go("table")); };
  const createTemplate = () => { store.createTemplateData(); go("table"); };

  // значение колонки из заготовленной строки по сопоставлению
  const cell = (r, key) => {
    const col = map[key];
    if (!col) return <span className="faint">—</span>;
    const v = { review_text: r.t, sentiment: r.s, object: r.obj, object_type: r.ot }[col];
    if (col === "meta_json") return <span className="faint">{`{src:${r.kind}}`}</span>;
    if (col === "user_id") return <span className="faint">u·{(r.t || "").length % 97}</span>;
    if (col === "created_at") return <span className="faint">2025-Q2</span>;
    return v || <span className="faint">—</span>;
  };
  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · ИМПОРТ ДАННЫХ"
        title="Импорт датасета"
        sub="Загрузите файл и сопоставьте его колонки с полями системы до добавления в проект."
        actions={<Btn onClick={() => go("overview")}>← Назад</Btn>}
      />

      {imported && (
        <div className="filter-banner" style={{ borderColor: "var(--pos)", background: "var(--pos-soft)" }}>
          <span className="ic" style={{ color: "var(--pos)", fontWeight: 700 }}>✓</span>
          <div>
            {store.state.datasetSource === "template"
              ? <>Пустой шаблонный набор создан — схема готова, <b>0 строк</b>.</>
              : <>Датасет импортирован — <b>{fmt(store.state.rows.length)}</b> строк в проекте.</>}
          </div>
          <button className="reset" onClick={() => go("table")}>Открыть датасет →</button>
        </div>
      )}

      <div className="sidebar-l">
        <div className="col">
          <Box label="Файл">
            {!picked ? (
              <div className="dropzone" onClick={() => setPicked(true)} style={{ cursor: "pointer" }}>
                <div className="big">Перетащите файл сюда</div>
                <p className="faint" style={{ margin: "6px 0 12px" }}>или</p>
                <Btn variant="primary" onClick={(e) => { setPicked(true); }}>Выбрать файл</Btn>
              </div>
            ) : (
              <div className="dropzone" style={{ paddingTop: 24, paddingBottom: 24 }}>
                <div className="big">reviews_q2.csv</div>
                <p className="faint" style={{ margin: "8px 0 12px" }}>файл выбран · готов к импорту</p>
                <Btn variant="ghost" onClick={() => setPicked(false)}>Выбрать другой</Btn>
              </div>
            )}
            <p className="faint" style={{ fontSize: 12, marginBottom: 0, marginTop: 14 }}>Формат определяется автоматически — поддерживаются CSV, JSON и JSONL.</p>
            {picked && <p className="faint" style={{ fontSize: 12, marginBottom: 0, marginTop: 6 }}>reviews_q2.csv · 1.4 МБ · {fmt(PREPARED.length)} строк</p>}
          </Box>

          {!imported && (
            <Box label="Начать с шаблона" tint>
              <p className="faint" style={{ fontSize: 12.5, marginTop: 0 }}>
                Создайте пустой набор с готовыми столбцами: текст, метка, тип данных, статус проверки и версия промпта.
              </p>
              <Btn variant="primary" style={{ width: "100%", whiteSpace: "normal" }} onClick={createTemplate}>
                ＋ Создать пустой шаблонный набор
              </Btn>
            </Box>
          )}

          {picked && (
            <Box label="Найденные проблемы">
              <div className="col" style={{ gap: 9 }}>
                {unmappedReq.length > 0 && (
                  <Alert warn>Не задано сопоставление обязательных полей: <b>{unmappedReq.map((f) => f.ru).join(", ")}</b></Alert>
                )}
                {conflicts.length > 0 && (
                  <Alert warn>Одна колонка назначена нескольким полям: <b>{conflicts.join(", ")}</b></Alert>
                )}
                <Alert warn>3 неизвестные метки приведены к 3 классам</Alert>
                <Alert warn>пустые строки будут пропущены при импорте</Alert>
                {canImport && (
                  <div className="alert" style={{ borderColor: "var(--pos)", background: "var(--pos-soft)" }}>
                    <span className="ic" style={{ color: "var(--pos)" }}>✓</span>
                    <div>Сопоставление полное — можно импортировать</div>
                  </div>
                )}
              </div>
            </Box>
          )}
        </div>

        <div className="col">
          {!picked ? (
            <Box flat tint>
              <div className="col center" style={{ gap: 10, padding: "40px 0", textAlign: "center" }}>
                <div style={{ fontSize: 16, fontWeight: 600 }}>Выберите файл, чтобы продолжить</div>
                <p className="faint" style={{ maxWidth: 420, margin: 0 }}>После выбора появятся сопоставление колонок, предпросмотр и кнопка подтверждения импорта.</p>
              </div>
            </Box>
          ) : (
            <>
              <Box label="Сопоставление основных полей" hint="поле системы → колонка файла">
                <table className="tbl">
                  <thead><tr><th>Поле системы</th><th></th><th>Колонка файла</th></tr></thead>
                  <tbody>
                    {SYS_FIELDS.filter((f) => MAIN_FIELD_KEYS.includes(f.key)).map((f) => {
                      const missing = f.req && !map[f.key];
                      const dup = map[f.key] && used[map[f.key]] > 1;
                      return (
                        <tr key={f.key}>
                          <td><span style={{ fontWeight: 600 }}>{f.ru}</span>{f.req && <span style={{ color: "var(--neg)" }}> *</span>}</td>
                          <td className="faint">←</td>
                          <td>
                            <SelField
                              value={map[f.key] || ""}
                              onChange={(v) => setField(f.key, v)}
                              options={[["", "— не задано —"], ...FILE_COLS.map((c) => [c, c])]}
                              style={{ maxWidth: 220, ...(missing || dup ? { borderColor: "var(--neg)", color: "var(--neg)" } : {}) }}
                            />
                            {missing && <div style={{ color: "var(--neg)", fontSize: 11.5, marginTop: 4 }}>обязательное поле не сопоставлено</div>}
                            {dup && <div style={{ color: "var(--neg)", fontSize: 11.5, marginTop: 4 }}>колонка уже используется</div>}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                <p className="faint" style={{ fontSize: 11.5, marginBottom: 0 }}>* обязательное поле · выберите колонку файла для каждого поля</p>
              </Box>

              <Box label="Сопоставление метаданных" hint="необязательные атрибуты">
                <div className="metadata-map">
                  {SYS_FIELDS.filter((f) => !MAIN_FIELD_KEYS.includes(f.key)).map((f) => (
                    <div key={f.key}>
                      <label className="field-label">{f.ru}</label>
                      <SelField value={map[f.key] || ""} onChange={(v) => setField(f.key, v)}
                        options={[["", "— не импортировать —"], ...FILE_COLS.map((c) => [c, c])]} />
                    </div>
                  ))}
                </div>
                <Hint>
                  Статус проверки читается как «проверено / не проверено». Поле происхождения определяет,
                  является строка синтетической или реальной. Все метаданные можно включить в экспорт.
                </Hint>
              </Box>

              <Box label="Предпросмотр" hint="как строки лягут после сопоставления">
                <div style={{ overflowX: "auto" }}>
                  <table className="tbl">
                    <thead><tr>{SYS_FIELDS.filter((f) => MAIN_FIELD_KEYS.includes(f.key)).map((f) => <th key={f.key}>{f.ru}{map[f.key] ? "" : " ⚠"}</th>)}</tr></thead>
                    <tbody>
                      {PREPARED.slice(0, 4).map((r, i) => (
                        <tr key={i}>
                          {SYS_FIELDS.filter((f) => MAIN_FIELD_KEYS.includes(f.key)).map((f) => (
                            <td key={f.key} className={f.key === "text" ? "txt" : ""}>{cell(r, f.key)}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Box>

              {importing ? (
                <Box flat tint>
                  <div className="row between center" style={{ marginBottom: 10 }}>
                    <span className="annot"><span className="spin" style={{ marginRight: 8 }}>◌</span>{importing.label}</span>
                    <span className="faint">{importing.pct}%</span>
                  </div>
                  <div className="prog"><div style={{ width: importing.pct + "%", transition: "width .12s" }}></div></div>
                </Box>
              ) : (
                <div className="row between">
                  <Btn variant="ghost" onClick={() => go("overview")}>← Назад</Btn>
                  <Btn variant="primary" onClick={doImport} disabled={!canImport} title={canImport ? "" : "Сначала завершите сопоставление обязательных полей"}>Подтвердить импорт · {fmt(PREPARED.length)} строк</Btn>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

/* ===== Окно 3. Датасет ===== */
const SEL_LIMIT = 12; // строк на страницу
function ScreenTable({ go }) {
  const store = useStore();
  const imported = store.state.imported;
  const allRows = datasetRows();
  const tot = datasetTotals();

  const [q, setQ] = React.useState("");
  const [cls, setCls] = React.useState("all");
  const [kind, setKind] = React.useState("all");
  const [status, setStatus] = React.useState("all");
  const [prompt, setPrompt] = React.useState("all");
  const [problem, setProblem] = React.useState(window.__problemFilter || null);
  const [sel, setSel] = React.useState(() => new Set());
  const [page, setPage] = React.useState(0);
  const [sort, setSort] = React.useState(null); // { key, dir: 1 | -1 }

  React.useEffect(() => { window.__problemFilter = null; }, []);

  const filtered = filterRows(allRows, { q, cls, src: "all", kind, status, prompt, problem });
  // сортировка: повторный клик меняет направление, третий — сбрасывает
  const sortVal = (r, key) => (key === "reviewed" ? (r.reviewed ? 1 : 0) : String(r[key] || ""));
  const sorted = sort
    ? [...filtered].sort((a, b) => {
        const av = sortVal(a, sort.key), bv = sortVal(b, sort.key);
        return (av > bv ? 1 : av < bv ? -1 : 0) * sort.dir;
      })
    : filtered;
  const clickSort = (key) => {
    setPage(0);
    setSort((s) => (!s || s.key !== key ? { key, dir: 1 } : s.dir === 1 ? { key, dir: -1 } : null));
  };
  const SortTh = ({ k, children }) => (
    <th className="sortable" onClick={() => clickSort(k)} title="Сортировать">
      {children}
      <span className="arr">{sort && sort.key === k ? (sort.dir === 1 ? "▲" : "▼") : "△"}</span>
    </th>
  );
  const pages = Math.max(1, Math.ceil(sorted.length / SEL_LIMIT));
  const curPage = Math.min(page, pages - 1);
  const shown = sorted.slice(curPage * SEL_LIMIT, curPage * SEL_LIMIT + SEL_LIMIT);

  const anyFilter = q || cls !== "all" || kind !== "all" || status !== "all" || prompt !== "all" || problem;
  const clearFilters = () => { setQ(""); setCls("all"); setKind("all"); setStatus("all"); setPrompt("all"); setProblem(null); setPage(0); };

  // версии промптов, реально присутствующие в датасете
  const promptVersions = Array.from(new Set(allRows.map((r) => r.v || "—"))).sort();

  const toggle = (id) => { const n = new Set(sel); n.has(id) ? n.delete(id) : n.add(id); setSel(n); };
  const allShownSelected = shown.length > 0 && shown.every((r) => sel.has(r.id));
  const toggleAll = () => {
    const n = new Set(sel);
    if (allShownSelected) shown.forEach((r) => n.delete(r.id));
    else shown.forEach((r) => n.add(r.id));
    setSel(n);
  };
  const selIds = [...sel];
  const selCount = selIds.length;
  const act = (fn) => { fn(); setSel(new Set()); };

  const problemCount = {
    "Пропущенная метка": problems().missing.length,
    "Возможные повторы": problems().dups.length,
    "Класс negative": allRows.filter((r) => r.s === "negative").length,
    "Короткие тексты": problems().short.length,
  };

  if (!imported) {
    return (
      <div className="screen">
        <ScreenHead crumb="ПРОЕКТ · ТАБЛИЦА ПРИМЕРОВ" title="Примеры датасета" sub="Поиск, фильтрация и открытие отдельных примеров." />
        <NotImported go={go} />
      </div>
    );
  }

  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · ТАБЛИЦА ПРИМЕРОВ"
        title="Примеры датасета"
        sub="Поиск, фильтрация и открытие отдельных примеров для проверки и редактирования."
        actions={<Btn variant="primary" onClick={() => go("annotate")}>→ К ручной разметке</Btn>}
      />

      {/* плашка активного фильтра по проблеме */}
      {problem && (
        <div className="filter-banner">
          <span className="ic" style={{ fontWeight: 700, color: "var(--accent)" }}>⚲</span>
          <div>Показаны строки с проблемой: <b>{problem}</b> · найдено {fmt(problemCount[problem] || 0)}</div>
          <button className="reset" onClick={() => { setProblem(null); setPage(0); }}>Сбросить фильтр</button>
        </div>
      )}

      {/* поиск + фильтры */}
      <Box flat tint style={{ marginBottom: "var(--gap)" }}>
        <div className="row wrap center">
          <div className="field fill" style={{ minWidth: 220, display: "flex", alignItems: "center", gap: 8, padding: "4px 11px" }}>
            <span>🔍</span>
            <input value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} placeholder="Поиск по тексту…"
              style={{ border: "none", background: "transparent", outline: "none", fontFamily: "inherit", fontSize: 13.5, width: "100%", color: "var(--ink)" }} />
          </div>
          <SelField value={cls} onChange={(v) => { setCls(v); setPage(0); }} options={[["all", "Класс: все"], ["positive", "positive"], ["negative", "negative"], ["neutral", "neutral"]]} style={{ minWidth: 140 }} />
          <SelField value={kind} onChange={(v) => { setKind(v); setPage(0); }} options={[["all", "Тип: все"], ["real", "реальные"], ["synth", "синтетические"]]} style={{ minWidth: 140 }} />
          <SelField value={status} onChange={(v) => { setStatus(v); setPage(0); }} options={[["all", "Статус: все"], ["reviewed", "проверенные"], ["unreviewed", "не проверенные"]]} style={{ minWidth: 160 }} />
          <SelField value={prompt} onChange={(v) => { setPrompt(v); setPage(0); }} options={[["all", "Промпт: все"], ...promptVersions.map((v) => [v, v === "—" ? "без версии" : v])]} style={{ minWidth: 140 }} />
          {anyFilter && <Btn sm variant="ghost" onClick={clearFilters}>Сбросить всё</Btn>}
        </div>
      </Box>

      <Box flat>
        {tot.added > 0 && (
          <div className="alert" style={{ marginBottom: 12, borderColor: "var(--accent)", background: "color-mix(in oklch, var(--accent) 10%, transparent)" }}>
            <span className="ic" style={{ color: "var(--accent)" }}>＋</span>
            <div>Добавлено <b>{fmt(tot.added)}</b> принятых синтетических примеров — выделены сверху.</div>
            <button className="reset" style={{ marginLeft: "auto" }} onClick={() => store.clearFresh()}>Убрать новые</button>
          </div>
        )}
        <div className="row between center" style={{ marginBottom: 10 }}>
          <span className="annot">{selCount > 0 ? `Выбрано: ${selCount}` : `Найдено: ${fmt(filtered.length)}`}</span>
          <div className="row wrap">
            <Btn sm disabled={selCount === 0} onClick={() => { store.setAnn(selIds[0]); go("annotate"); }}>Открыть</Btn>
            <Btn sm disabled={selCount === 0} onClick={() => act(() => store.setReviewed(selIds, true))}>Отметить проверенными</Btn>
            <Btn sm variant="ghost" disabled={selCount === 0} onClick={() => act(() => store.setReviewed(selIds, false))}>Снять отметку</Btn>
            <Btn sm variant="danger" disabled={selCount === 0} onClick={() => act(() => store.removeRows(selIds))}>Удалить</Btn>
            <Btn sm disabled={selCount === 0} onClick={() => go("export")}>Экспортировать выбранные</Btn>
          </div>
        </div>
        <div style={{ overflowX: "auto" }}>
          <table className="tbl">
            <thead>
              <tr>
                <th onClick={toggleAll} style={{ cursor: "pointer" }}><Check on={allShownSelected} /></th>
                <SortTh k="t">Текст</SortTh>
                <SortTh k="s">Метка</SortTh>
                <SortTh k="kind">Тип</SortTh>
                <SortTh k="reviewed">Статус</SortTh>
                <SortTh k="v">Промпт</SortTh>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {shown.length === 0 && (
                <tr><td colSpan={7} className="faint" style={{ textAlign: "center", padding: "26px 0" }}>
                  {allRows.length === 0
                    ? "Набор пуст — столбцы созданы, данные ещё не добавлены"
                    : "Под фильтр ничего не подходит"}
                </td></tr>
              )}
              {shown.map((r) => (
                <tr key={r.id} className={r.kind === "synth" ? "synth" : ""}>
                  <td onClick={() => toggle(r.id)} style={{ cursor: "pointer" }}><Check on={sel.has(r.id)} /></td>
                  <td className="txt" title={r.t}>
                    {r.fresh && <span className="tag" style={{ marginRight: 6, borderColor: "var(--accent)", color: "var(--accent)" }}>новый</span>}
                    {r.dup && <span className="tag" style={{ marginRight: 6, borderColor: "oklch(0.7 0.12 75)", color: "oklch(0.55 0.12 60)" }}>повтор</span>}
                    {r.t}
                  </td>
                  <td>{r.s ? <span className="row center" style={{ gap: 6 }}><SentDot s={r.s} />{r.s}</span> : <span style={{ color: "var(--neg)" }}>● нет метки</span>}</td>
                  <td>{r.kind === "synth" ? <Tag kind="synth">синт.</Tag> : <Tag kind="real">реальн.</Tag>}</td>
                  <td>{r.reviewed ? <span className="faint">✓ проверен</span> : <span style={{ color: "var(--neg)" }}>● не проверен</span>}</td>
                  <td className="faint">{r.v === "—" ? <span title="реальные данные — без версии">—</span> : r.v}</td>
                  <td><Btn sm variant="ghost" onClick={() => { store.setAnn(r.id); go("annotate"); }}>›</Btn></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="row between center" style={{ marginTop: 12 }}>
          <span className="faint">Показано {shown.length} из {fmt(filtered.length)}{filtered.length !== allRows.length ? ` (всего ${fmt(allRows.length)})` : ""} · синтетические выделены цветом</span>
          <div className="row">
            <Btn sm variant="ghost" disabled={curPage === 0} onClick={() => setPage(curPage - 1)}>‹</Btn>
            <Btn sm variant="ghost">{curPage + 1} / {pages}</Btn>
            <Btn sm variant="ghost" disabled={curPage >= pages - 1} onClick={() => setPage(curPage + 1)}>›</Btn>
          </div>
        </div>
      </Box>
    </div>
  );
}

/* мини-селект на основе нативного <select>, стилизованный под field */
function SelField({ value, onChange, options, style }) {
  return (
    <div className="field fake between" style={{ position: "relative", ...style }}>
      <span style={{ color: "var(--ink)" }}>{(options.find((o) => o[0] === value) || [, value])[1]}</span>
      <span>▾</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}
        style={{ position: "absolute", inset: 0, opacity: 0, cursor: "pointer", width: "100%", height: "100%" }}>
        {options.map((o) => <option key={o[0]} value={o[0]}>{o[1]}</option>)}
      </select>
    </div>
  );
}

/* ===== Окно 4. Карточка ручной разметки ===== */
const OBJ_TYPES = ["человек", "организация", "событие", "продукт", "другое"];
/* служебные слова, которые не предлагаем как объект оценки */
const OBJ_STOP = new Set(["и","в","во","на","по","с","со","за","до","от","об","из","что","как","но","же","ли","бы","не","ни","это","был","была","было","были","есть","для","при","про","над","под","без","или","то","так","уже","ещё","еще","очень","самый","свой","его","её","их","мой","все","всё","вот","день","год","час","раз","даже","почти","только","чем","себя","меня","нет"]);
/* кандидаты в объект оценки — значимые слова самого предложения */
function sentenceTokens(t) {
  const words = (t || "").match(/[А-Яа-яЁёA-Za-z]+/g) || [];
  const seen = new Set(); const out = [];
  for (const w of words) {
    const lw = w.toLowerCase();
    if (lw.length < 4 || OBJ_STOP.has(lw) || seen.has(lw)) continue;
    seen.add(lw); out.push(w);
  }
  return out;
}
function ScreenAnnotate({ go }) {
  const store = useStore();
  const imported = store.state.imported;
  const rows = store.state.rows;

  // горячие клавиши: 1/2/3 — метка, ←/→ — переход, Enter — сохранить и далее
  React.useEffect(() => {
    const onKey = (e) => {
      if (/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
      const st = Store.state;
      if (!st.imported || !st.rows.length) return;
      const row = st.rows.find((x) => x.id === st.annId) || st.rows[0];
      if (e.key === "1") Store.updateRow(row.id, { s: "positive" });
      else if (e.key === "2") Store.updateRow(row.id, { s: "negative" });
      else if (e.key === "3") Store.updateRow(row.id, { s: "neutral" });
      else if (e.key === "ArrowLeft") Store.annNeighbor(-1);
      else if (e.key === "ArrowRight") Store.annNeighbor(1);
      else if (e.key === "Enter" && row.s) { Store.updateRow(row.id, { reviewed: true }); Store.annNeighbor(1); }
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  if (!imported) {
    return (
      <div className="screen">
        <ScreenHead crumb="ПРОЕКТ · РУЧНАЯ РАЗМЕТКА" title="Карточка примера" sub="Проверьте один пример, исправьте метку и параметры." />
        <NotImported go={go} />
      </div>
    );
  }
  if (rows.length === 0) {
    return (
      <div className="screen">
        <ScreenHead
          crumb="ПРОЕКТ · РУЧНАЯ РАЗМЕТКА"
          title="Карточка примера"
          sub="Структура датасета создана, но размечать пока нечего."
          actions={<Btn onClick={() => go("table")}>← К датасету</Btn>}
        />
        <Box flat tint>
          <div className="col center" style={{ gap: 14, padding: "40px 0", textAlign: "center" }}>
            <div style={{ fontSize: 17, fontWeight: 600 }}>В наборе пока нет строк</div>
            <p className="faint" style={{ maxWidth: 430, margin: 0 }}>
              Пустой шаблон содержит только столбцы. Добавьте или импортируйте данные, чтобы начать ручную разметку.
            </p>
            <Btn variant="primary" onClick={() => go("import")}>↥ Импортировать данные</Btn>
          </div>
        </Box>
      </div>
    );
  }

  const idx = Math.max(0, rows.findIndex((r) => r.id === store.state.annId));
  const r = rows[idx] || rows[0];
  const reviewedCount = rows.filter((x) => x.reviewed).length;
  const pct = Math.round((reviewedCount / rows.length) * 100);

  const setLabel = (s) => store.updateRow(r.id, { s });
  const setType = (ot) => store.updateRow(r.id, { ot: r.ot === ot ? "" : ot });
  const saveNext = () => { store.updateRow(r.id, { reviewed: true }); store.annNeighbor(1); };

  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · РУЧНАЯ РАЗМЕТКА"
        title="Карточка примера"
        sub="Проверьте один пример, исправьте метку, объект оценки и параметры."
        actions={<Btn onClick={() => go("table")}>← К датасету</Btn>}
      />

      {/* прогресс */}
      <Box flat tint style={{ marginBottom: "var(--gap)" }}>
        <div className="row between center">
          <span className="annot">Пример {idx + 1} из {rows.length} · проверено {reviewedCount}</span>
          <div className="fill" style={{ maxWidth: 420 }}><div className="prog"><div style={{ width: pct + "%" }}></div></div></div>
          <span className="faint">{pct}%</span>
        </div>
      </Box>

      <div className="sidebar-2">
        <div className="col">
          <Box label="Текст примера" hint="метка и объект применяются к этому тексту">
            <div style={{ fontSize: 19, lineHeight: 1.6, padding: "8px 4px" }}>
              «{r.t.split(new RegExp(`(${r.obj ? r.obj.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") : "\u0000"})`, "i")).map((part, i) =>
                r.obj && part.toLowerCase() === r.obj.toLowerCase() ? <span key={i} className="tok">{part}</span> : <React.Fragment key={i}>{part}</React.Fragment>
              )}»
            </div>
          </Box>

          <Box label="Метка тональности" hint={r.s ? `выбрана: ${r.s}` : "не задана"}>
            <div className="row wrap">
              <Chip tone="pos" active={r.s === "positive"} onClick={() => setLabel("positive")}>{r.s === "positive" ? "✓ " : ""}positive</Chip>
              <Chip tone="neg" active={r.s === "negative"} onClick={() => setLabel("negative")}>{r.s === "negative" ? "✓ " : ""}negative</Chip>
              <Chip tone="neu" active={r.s === "neutral"} onClick={() => setLabel("neutral")}>{r.s === "neutral" ? "✓ " : ""}neutral</Chip>
            </div>
            {!r.s && <p className="faint" style={{ fontSize: 12, margin: "10px 0 0", color: "var(--neg)" }}>Метка не задана — выберите класс.</p>}
          </Box>

          <div className="cols-2">
            <Box label="Объект оценки" hint="выберите слово из текста">
              {(() => {
                const tokens = sentenceTokens(r.t);
                const isSel = (o) => r.obj && r.obj.toLowerCase() === o.toLowerCase();
                // если у строки уже есть объект, которого нет среди слов текста — покажем его отдельным выбранным чипом
                const extra = r.obj && !tokens.some((o) => o.toLowerCase() === r.obj.toLowerCase()) ? [r.obj] : [];
                const chips = [...extra, ...tokens];
                return (
                  <>
                    <div className="row wrap">
                      {chips.length === 0 && <span className="faint" style={{ fontSize: 12.5 }}>В тексте нет подходящих слов</span>}
                      {chips.map((o) => (
                        <Chip key={o} active={isSel(o)} onClick={() => store.updateRow(r.id, { obj: isSel(o) ? "" : o.toLowerCase() })}>{isSel(o) ? "✓ " : ""}{o}</Chip>
                      ))}
                    </div>
                    <p className="faint" style={{ fontSize: 12, marginBottom: 0, marginTop: 10 }}>
                      {r.obj ? <>Объект оценки: <b style={{ color: "var(--ink)" }}>{r.obj}</b>{tokens.some((o) => o.toLowerCase() === r.obj.toLowerCase()) ? " — подсвечен в тексте" : ""}. Нажмите ещё раз, чтобы снять.</> : "Отметьте слово из предложения, к которому относится тональность. На пример приходится один объект."}
                    </p>
                  </>
                );
              })()}
            </Box>
            <Box label="Тип объекта">
              <div className="row wrap">
                {OBJ_TYPES.map((t) => (
                  <Chip key={t} active={r.ot === t} onClick={() => setType(t)}>{t}</Chip>
                ))}
              </div>
            </Box>
          </div>

          <Box label="Комментарий разметчика">
            <textarea className="field" value={r.comment} placeholder="заметка по разметке…"
              onChange={(e) => store.updateRow(r.id, { comment: e.target.value })}
              style={{ minHeight: 56, resize: "vertical", fontFamily: "inherit", lineHeight: 1.5 }} />
          </Box>

          <div className="row between center">
            <Btn variant="danger" onClick={() => { store.removeRows([r.id]); }}>Удалить</Btn>
            <div className="row">
              <Btn variant="ghost" onClick={() => store.annNeighbor(1)}>Пропустить</Btn>
              <Btn onClick={() => store.updateRow(r.id, { reviewed: true })}>Сохранить</Btn>
              <Btn variant="primary" disabled={!r.s} onClick={saveNext}>Сохранить и следующий →</Btn>
            </div>
          </div>
          <p className="faint" style={{ fontSize: 11.5, margin: 0, textAlign: "right" }}>
            Горячие клавиши: <b>1/2/3</b> — метка · <b>←/→</b> — переход · <b>Enter</b> — сохранить и далее
          </p>
        </div>

        <div className="col">
          <Box label="Метаданные">
            <table className="tbl">
              <tbody>
                <tr><td className="faint">Происхождение</td><td>{r.kind === "synth" ? <Tag kind="synth">синтетический</Tag> : <Tag kind="real">реальный</Tag>}</td></tr>
                <tr><td className="faint">Версия промпта</td><td>{r.v}</td></tr>
                <tr><td className="faint">Статус</td><td>{r.reviewed ? <span style={{ color: "var(--pos)" }}>✓ проверен</span> : <span style={{ color: "var(--neg)" }}>не проверен</span>}</td></tr>
                <tr><td className="faint">ID</td><td className="faint">{r.id}</td></tr>
              </tbody>
            </table>
          </Box>
          <Box label="Навигация по очереди" flat tint>
            <div className="row between center">
              <Btn sm variant="ghost" disabled={idx === 0} onClick={() => store.annNeighbor(-1)}>‹ Предыдущий</Btn>
              <span className="faint">{idx + 1} / {rows.length}</span>
              <Btn sm variant="ghost" disabled={idx >= rows.length - 1} onClick={() => store.annNeighbor(1)}>Следующий ›</Btn>
            </div>
          </Box>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { ScreenOverview, ScreenImport, ScreenTable, ScreenAnnotate, SelField, NotImported });
