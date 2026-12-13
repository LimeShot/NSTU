/* screens1.jsx - окна 1-4 */

const FLOW_STEPS = [
  { id: "import", n: "1", name: "Импорт" },
  { id: "table", n: "2", name: "Датасет" },
  { id: "annotate", n: "3", name: "Ручная разметка" },
  { id: "generate", n: "4", name: "Генерация" },
  { id: "review", n: "5", name: "Проверка синтетики" },
  { id: "export", n: "6", name: "Качество и экспорт" },
];

const DEMO_IMPORT = [
  { t: "Новый интерфейс стал заметно понятнее", s: "positive", object: "интерфейс", objectType: "продукт", kind: "real", ok: true },
  { t: "После обновления приложение перестало запускаться", s: "negative", object: "приложение", objectType: "продукт", kind: "real", ok: false },
  { t: "Доставка заняла четыре дня", s: "neutral", object: "доставка", objectType: "событие", kind: "real", ok: true },
  { t: "Оператор подробно объяснил порядок возврата", s: "pos", object: "оператор", objectType: "человек", kind: "real", ok: false, meta: { original_sentiment: "pos" } },
  { t: "Стоимость подписки выросла без предупреждения", s: "negative", object: "подписка", objectType: "продукт", kind: "real", ok: false },
  { t: "Сервис", s: "mixed", object: "сервис", objectType: "организация", kind: "real", ok: false, meta: { original_sentiment: "mixed" } },
  { t: "Покупка прошла быстро и без лишних шагов", s: "positive", object: "покупка", objectType: "событие", kind: "real", ok: true },
  { t: "Поддержка отвечает по стандартному расписанию", s: "neutral", object: "поддержка", objectType: "организация", kind: "real", ok: true },
];

const SELECT_OPTIONS = {
  sentiment: [
    { value: "all", label: "Класс: все" },
    { value: "positive", label: "Класс: positive" },
    { value: "negative", label: "Класс: negative" },
    { value: "neutral", label: "Класс: neutral" },
  ],
  kind: [
    { value: "all", label: "Тип: все" },
    { value: "real", label: "Тип: реальные" },
    { value: "synth", label: "Тип: синтетические" },
  ],
  status: [
    { value: "all", label: "Статус: все" },
    { value: "verified", label: "Статус: проверен" },
    { value: "unverified", label: "Статус: не проверен" },
  ],
  version: [
    { value: "all", label: "Версия промпта: все" },
    { value: "—", label: "Без промпта" },
    { value: "v2", label: "Версия: v2" },
    { value: "v3", label: "Версия: v3" },
    { value: "v4", label: "Версия: v4" },
  ],
};

function ScreenOverview({ go }) {
  useStore();
  const tot = datasetTotals();
  const [chart, setChart] = React.useState("bars");
  const openProblem = (label) => { window.__problemFilter = label; go("table"); };
  const unchecked = Math.max(0, tot.total - tot.reviewed);
  const negativePct = Math.round((tot.cls.negative / tot.total) * 100);
  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · ОБЗОР"
        title="Анализ тональности — отзывы Q2"
        sub="Общее состояние датасета и переход к следующему шагу."
        actions={<><Btn onClick={() => go("import")}>Загрузить датасет</Btn><Btn variant="primary" onClick={() => go("generate")}>Настроить генерацию</Btn></>}
      />
      <Box label="Назначение" tint style={{ marginBottom: "var(--gap)" }}>
        <p className="lead">Инструмент готовит и генерирует <b>синтетические данные для анализа тональности</b> русскоязычных текстов. Данные, настройки и результаты проверки сохраняются в браузере.</p>
      </Box>
      <Box label="Основной сценарий" hint="нажмите шаг, чтобы перейти" style={{ marginBottom: "var(--gap)" }}>
        <div className="flow">
          {FLOW_STEPS.map((step, index) => (
            <React.Fragment key={step.id}>
              <button className="flow-node" onClick={() => go(step.id)}><span className="step">Шаг {step.n}</span><span className="name">{step.name}</span></button>
              {index < FLOW_STEPS.length - 1 && <span className="flow-arrow">→</span>}
            </React.Fragment>
          ))}
        </div>
      </Box>
      <div className="cols-4" style={{ marginBottom: "var(--gap)" }}>
        <Box><Stat num={fmt(tot.total)} label="всего примеров" /></Box>
        <Box><Stat num={fmt(tot.real)} label="реальные" /></Box>
        <Box><Stat num={fmt(tot.synth)} label="синтетические" /></Box>
        <Box><Stat num={`${fmt(tot.reviewed)} / ${fmt(unchecked)}`} label="проверено / не проверено" /></Box>
      </div>
      <div className="sidebar-2">
        <div className="col">
          <Box label="Распределение по классам" hint="переключите отображение">
            <Seg options={[{ v: "bars", l: "Столбцы" }, { v: "pie", l: "Доли" }]} value={chart} onChange={setChart} />
            {chart === "bars" ? (
              <div className="barset" style={{ marginTop: 14 }}>
                <Bar label="Positive" value={tot.cls.positive} max={tot.total} tone="pos" count={fmt(tot.cls.positive)} />
                <Bar label="Negative" value={tot.cls.negative} max={tot.total} tone="neg" count={fmt(tot.cls.negative)} />
                <Bar label="Neutral" value={tot.cls.neutral} max={tot.total} tone="neu" count={fmt(tot.cls.neutral)} />
              </div>
            ) : (
              <div className="pie-summary">
                {["positive", "negative", "neutral"].map((key) => <div key={key}><SentDot s={key} /><b>{Math.round(tot.cls[key] / tot.total * 100)}%</b><span>{key}</span></div>)}
              </div>
            )}
          </Box>
          <Box label="Тип задачи">
            <div className="row wrap center"><b>Анализ тональности текста</b><span className="faint">3 класса · объект оценки включён</span></div>
          </Box>
        </div>
        <Box label="Предупреждения" hint="нажмите, чтобы открыть строки">
          <div className="col" style={{ gap: 10 }}>
            <Alert warn onClick={() => openProblem("Пропущенная метка")}>Пропущена метка — <b>318 строк</b></Alert>
            <Alert warn onClick={() => openProblem("Возможные повторы")}>Возможные повторы — <b>74 строки</b></Alert>
            <Alert onClick={() => openProblem("Класс negative")}>Доля negative — <b>{negativePct}%</b></Alert>
          </div>
        </Box>
      </div>
      <Box label="Быстрые действия" style={{ marginTop: "var(--gap)" }} tint>
        <div className="row wrap">
          <Btn onClick={() => go("import")}>↥ Загрузить датасет</Btn>
          <Btn onClick={() => go("table")}>▦ Открыть датасет</Btn>
          <Btn onClick={() => go("generate")}>⚙ Настроить генерацию</Btn>
          <Btn onClick={() => go("review")}>✓ Проверить синтетику</Btn>
          <Btn onClick={() => go("export")}>⤓ Экспортировать</Btn>
        </div>
      </Box>
    </div>
  );
}

function ScreenImport({ go }) {
  const store = useStore();
  const [loading, setLoading] = React.useState(false);
  const [loaded, setLoaded] = React.useState(false);
  const [message, setMessage] = React.useState("");
  const [mapping, setMapping] = React.useState({
    review_text: "text", sentiment: "sentiment", object: "object", object_type: "objectType", meta_json: "metadata",
  });
  const loadDemo = () => {
    setLoading(true);
    setMessage("");
    setTimeout(() => { setLoading(false); setLoaded(true); }, 450);
  };
  const confirm = () => {
    const sourceRows = DEMO_IMPORT.map((row) => ({
      review_text: row.t,
      sentiment: row.s,
      object: row.object,
      object_type: row.objectType,
      meta_json: row.meta || {},
    }));
    const targets = { text: "t", sentiment: "s", object: "object", objectType: "objectType", metadata: "meta" };
    const mappedRows = sourceRows.map((sourceRow) => {
      const result = { kind: "real", ok: false };
      Object.entries(mapping).forEach(([column, target]) => {
        if (target !== "skip") result[targets[target]] = sourceRow[column];
      });
      return result;
    });
    const count = store.importRows(mappedRows, "demo_reviews_q2.csv");
    setMessage(`Добавлено ${count} строк искусственного набора`);
  };
  const fieldOptions = [
    { value: "text", label: "Текст *" }, { value: "sentiment", label: "Метка тональности *" },
    { value: "object", label: "Объект оценки" }, { value: "objectType", label: "Тип объекта" },
    { value: "metadata", label: "Метаданные" }, { value: "skip", label: "Не импортировать" },
  ];
  return (
    <div className="screen">
      <ScreenHead crumb="ПРОЕКТ · ИМПОРТ ДАННЫХ" title="Импорт датасета"
        sub="Для прототипа кнопка загружает подготовленный искусственный набор данных."
        actions={<Btn onClick={() => go("overview")}>← Назад</Btn>} />
      <div className="sidebar-l">
        <div className="col">
          <Box label="Файл">
            <button className={`dropzone ${loaded ? "loaded" : ""}`} onClick={loadDemo}>
              <div className="big">{loading ? "Загрузка…" : loaded ? "Демо-набор загружен" : "Загрузить демо-датасет"}</div>
              <p className="faint">{loaded ? "demo_reviews_q2.csv · 8 строк" : "Искусственные CSV-данные для демонстрации"}</p>
              <span className="btn primary">{loaded ? "Загрузить заново" : "Выбрать файл"}</span>
            </button>
          </Box>
          <Box label="Найденные проблемы">
            {loaded ? <div className="col" style={{ gap: 9 }}>
              <Alert warn>2 нестандартные метки будут нормализованы: «pos», «mixed»</Alert>
              <Alert warn>1 текст короче трёх слов</Alert>
            </div> : <p className="faint">Проблемы появятся после загрузки набора.</p>}
          </Box>
        </div>
        <div className="col">
          <Box label="Сопоставление колонок" hint="изменения применяются к демо-импорту">
            <table className="tbl">
              <thead><tr><th>Колонка файла</th><th></th><th>Поле системы</th></tr></thead>
              <tbody>
                {Object.keys(mapping).map((column) => (
                  <tr key={column}><td><Tag>{column}</Tag></td><td>→</td><td>
                    <Field type="select" value={mapping[column]} options={fieldOptions}
                      onChange={(value) => setMapping({ ...mapping, [column]: value })} />
                  </td></tr>
                ))}
              </tbody>
            </table>
          </Box>
          <Box label="Предпросмотр" hint={loaded ? "первые строки искусственного набора" : "сначала загрузите набор"}>
            {loaded ? <div style={{ overflowX: "auto" }}><table className="tbl">
              <thead><tr><th>review_text</th><th>sentiment</th><th>object</th><th>object_type</th></tr></thead>
              <tbody>{DEMO_IMPORT.slice(0, 4).map((row, index) => <tr key={index}>
                <td className="txt">{row.t}</td><td>{row.s}</td><td>{row.object}</td><td>{row.objectType}</td>
              </tr>)}</tbody>
            </table></div> : <Placeholder>Предпросмотр ещё не сформирован</Placeholder>}
          </Box>
          {message && <Alert>{message}</Alert>}
          <div className="row between">
            <Btn variant="ghost" onClick={() => go("overview")}>← Назад</Btn>
            <Btn variant="primary" disabled={!loaded || Boolean(message)} onClick={confirm}>Подтвердить импорт</Btn>
          </div>
          {message && <Btn variant="primary" onClick={() => go("table")}>Открыть импортированные строки →</Btn>}
        </div>
      </div>
    </div>
  );
}

function problemMatches(row, problem) {
  if (!problem) return true;
  if (problem === "Класс negative") return row.s === "negative";
  if (problem === "Короткие тексты") return row.t.trim().split(/\s+/).length < 3;
  if (problem === "Неизвестные метки") return Boolean(row.meta?.original_sentiment);
  if (problem === "Пропущенная метка") return !row.s;
  if (problem === "Возможные повторы") return ["d-03", "d-04"].includes(row.id);
  return true;
}

function ScreenTable({ go }) {
  const store = useStore();
  const allRows = datasetRows();
  const tot = datasetTotals();
  const [query, setQuery] = React.useState("");
  const [sentiment, setSentiment] = React.useState("all");
  const [kind, setKind] = React.useState("all");
  const [status, setStatus] = React.useState("all");
  const [version, setVersion] = React.useState("all");
  const [problem, setProblem] = React.useState(window.__problemFilter || "");
  const [selected, setSelected] = React.useState([]);
  const [page, setPage] = React.useState(1);
  const [notice, setNotice] = React.useState("");
  const pageSize = 6;
  const filtered = allRows.filter((row) =>
    (!query || row.t.toLowerCase().includes(query.toLowerCase())) &&
    (sentiment === "all" || row.s === sentiment) &&
    (kind === "all" || row.kind === kind) &&
    (status === "all" || (status === "verified" ? row.ok : !row.ok)) &&
    (version === "all" || row.v === version) &&
    problemMatches(row, problem)
  );
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const visible = filtered.slice((Math.min(page, pages) - 1) * pageSize, Math.min(page, pages) * pageSize);
  const selectedSet = new Set(selected);
  const toggle = (id) => setSelected(selectedSet.has(id) ? selected.filter((item) => item !== id) : [...selected, id]);
  const selectVisible = () => setSelected(visible.every((row) => selectedSet.has(row.id)) ? selected.filter((id) => !visible.some((row) => row.id === id)) : [...new Set([...selected, ...visible.map((row) => row.id)])]);
  const clearProblem = () => { window.__problemFilter = null; setProblem(""); };
  const openRecord = (id) => { store.setActiveRecord(id); go("annotate"); };
  const act = (label, fn) => {
    if (!selected.length) return;
    fn();
    setNotice(`${label}: ${selected.length} строк`);
    setSelected([]);
  };
  React.useEffect(() => { setPage(1); }, [query, sentiment, kind, status, version, problem]);
  return (
    <div className="screen">
      <ScreenHead crumb="ПРОЕКТ · ДАТАСЕТ" title="Датасет"
        sub="Поиск, фильтрация, массовые операции и открытие записей для редактирования."
        actions={<Btn variant="primary" onClick={() => openRecord(visible[0]?.id || allRows[0]?.id)}>→ К ручной разметке</Btn>} />
      {problem && <div className="filter-banner"><span>⚲</span><div>Активная проблема: <b>{problem}</b> · найдено {filtered.length}</div><button className="reset" onClick={clearProblem}>Сбросить</button></div>}
      <Box flat tint style={{ marginBottom: "var(--gap)" }}>
        <div className="row wrap center">
          <Field value={query} placeholder="Поиск по тексту…" onChange={setQuery} style={{ minWidth: 230, flex: 1 }} />
          <Field type="select" value={sentiment} options={SELECT_OPTIONS.sentiment} onChange={setSentiment} />
          <Field type="select" value={kind} options={SELECT_OPTIONS.kind} onChange={setKind} />
          <Field type="select" value={status} options={SELECT_OPTIONS.status} onChange={setStatus} />
          <Field type="select" value={version} options={SELECT_OPTIONS.version} onChange={setVersion} />
        </div>
      </Box>
      {notice && <Alert>{notice}</Alert>}
      <Box flat>
        {tot.added > 0 && <div className="alert info" style={{ marginBottom: 12 }}><span>＋</span><div>В проект добавлено <b>{fmt(tot.added)}</b> новых записей.</div></div>}
        <div className="row between center" style={{ marginBottom: 10 }}>
          <span className="annot">Выбрано: {selected.length}</span>
          <div className="row wrap">
            <Btn sm disabled={selected.length !== 1} onClick={() => openRecord(selected[0])}>Открыть</Btn>
            <Btn sm disabled={!selected.length} onClick={() => act("Проверено", () => store.verifyRecords(selected, true))}>Отметить проверенными</Btn>
            <Btn sm variant="ghost" disabled={!selected.length} onClick={() => act("Проверка снята", () => store.verifyRecords(selected, false))}>Снять проверку</Btn>
            <Btn sm variant="danger" disabled={!selected.length} onClick={() => act("Удалено", () => store.deleteRecords(selected))}>Удалить</Btn>
            <Btn sm disabled={!selected.length} onClick={() => downloadRows(allRows.filter((row) => selectedSet.has(row.id)), "jsonl", "tonlab-selected")}>Экспортировать выбранные</Btn>
          </div>
        </div>
        <div style={{ overflowX: "auto" }}><table className="tbl">
          <thead><tr><th><Check on={visible.length > 0 && visible.every((row) => selectedSet.has(row.id))} onClick={selectVisible} label="Выбрать видимые строки" /></th><th>Текст</th><th>Метка</th><th>Тип</th><th>Статус</th><th>Промпт</th><th></th></tr></thead>
          <tbody>{visible.map((row) => <tr key={row.id} className={`${row.kind === "synth" ? "synth" : ""} ${selectedSet.has(row.id) ? "selected" : ""}`}>
            <td><Check on={selectedSet.has(row.id)} onClick={() => toggle(row.id)} label={`Выбрать ${row.id}`} /></td>
            <td className="txt" title={row.t}>{row.fresh && <Tag>новый</Tag>} {row.t}</td>
            <td><span className="row center" style={{ gap: 6 }}><SentDot s={row.s} />{row.s}</span></td>
            <td>{row.kind === "synth" ? <Tag kind="synth">синт.</Tag> : <Tag kind="real">реальн.</Tag>}</td>
            <td>{row.ok ? <span className="faint">✓ проверен</span> : <span className="negative">● не проверен</span>}</td>
            <td className="faint">{row.v}</td>
            <td><Btn sm variant="ghost" onClick={() => openRecord(row.id)}>›</Btn></td>
          </tr>)}</tbody>
        </table></div>
        {!visible.length && <Placeholder>По выбранным фильтрам записей нет</Placeholder>}
        <div className="row between center" style={{ marginTop: 12 }}>
          <span className="faint">Показано {visible.length} из {filtered.length} доступных строк · всего в проекте {fmt(tot.total)}</span>
          <div className="row"><Btn sm variant="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>‹</Btn><Btn sm variant="ghost">{Math.min(page, pages)} / {pages}</Btn><Btn sm variant="ghost" disabled={page >= pages} onClick={() => setPage(page + 1)}>›</Btn></div>
        </div>
      </Box>
    </div>
  );
}

function ScreenAnnotate({ go }) {
  const store = useStore();
  const rows = datasetRows();
  const active = getRecord(store.state.activeRecordId);
  const index = Math.max(0, rows.findIndex((row) => row.id === active?.id));
  const [draft, setDraft] = React.useState(active ? { ...active } : null);
  const [notice, setNotice] = React.useState("");
  const [showHistory, setShowHistory] = React.useState(false);
  React.useEffect(() => { setDraft(active ? { ...active } : null); setNotice(""); }, [active?.id]);
  if (!draft) return <div className="screen"><ScreenHead crumb="ПРОЕКТ · РАЗМЕТКА" title="Нет записей" actions={<Btn onClick={() => go("table")}>← К датасету</Btn>} /><Placeholder>Добавьте или импортируйте записи</Placeholder></div>;
  const patch = (key, value) => setDraft({ ...draft, [key]: value });
  const save = () => { store.updateRecord(draft.id, draft); setNotice("Изменения сохранены"); };
  const move = (delta) => {
    const next = rows[(index + delta + rows.length) % rows.length];
    if (next) store.setActiveRecord(next.id);
  };
  const saveNext = () => { store.updateRecord(draft.id, { ...draft, ok: true }); move(1); };
  const remove = () => { store.deleteRecords([draft.id]); go("table"); };
  const progress = rows.length ? Math.round(((index + 1) / rows.length) * 100) : 0;
  return (
    <div className="screen">
      <ScreenHead crumb="ПРОЕКТ · РУЧНАЯ РАЗМЕТКА" title="Карточка примера"
        sub="Все поля редактируются и сохраняются в общем состоянии проекта."
        actions={<Btn onClick={() => go("table")}>← К датасету</Btn>} />
      <Box flat tint style={{ marginBottom: "var(--gap)" }}>
        <div className="row between center"><Btn sm variant="ghost" onClick={() => move(-1)}>← Предыдущий</Btn><span className="annot">Запись {index + 1} из {rows.length}</span><div className="fill" style={{ maxWidth: 360 }}><div className="prog"><div style={{ width: `${progress}%` }}></div></div></div><span>{progress}%</span><Btn sm variant="ghost" onClick={() => move(1)}>Следующий →</Btn></div>
      </Box>
      {notice && <Alert>{notice}</Alert>}
      <div className="sidebar-2">
        <div className="col">
          <Box label="Текст примера">
            <textarea className="field textarea-lg" value={draft.t} onChange={(e) => patch("t", e.target.value)} />
          </Box>
          <Box label="Метка тональности">
            <div className="row wrap">{["positive", "negative", "neutral"].map((value) => <Chip key={value} tone={value.slice(0, 3)} active={draft.s === value} onClick={() => patch("s", value)}>{draft.s === value ? "✓ " : ""}{value}</Chip>)}</div>
          </Box>
          <div className="cols-2">
            <Box label="Объект оценки"><Field value={draft.object || ""} placeholder="Например, приложение" onChange={(value) => patch("object", value)} /></Box>
            <Box label="Тип объекта"><div className="row wrap">{["человек", "организация", "событие", "продукт", "другое"].map((value) => <Chip key={value} active={draft.objectType === value} onClick={() => patch("objectType", value)}>{value}</Chip>)}</div></Box>
          </div>
          <Box label="Комментарий разметчика"><textarea className="field" rows="3" value={draft.comment || ""} placeholder="Комментарий к решению" onChange={(e) => patch("comment", e.target.value)} /></Box>
          <div className="row between center">
            <Btn variant="danger" onClick={remove}>Удалить</Btn>
            <div className="row"><Btn variant="ghost" onClick={() => move(1)}>Пропустить</Btn><Btn onClick={save}>Сохранить</Btn><Btn variant="primary" onClick={saveNext}>Сохранить и следующий →</Btn></div>
          </div>
        </div>
        <div className="col">
          <Box label="Метаданные">
            <table className="tbl"><tbody>
              <tr><td className="faint">Происхождение</td><td>{draft.kind === "synth" ? <Tag kind="synth">синтетический</Tag> : <Tag kind="real">реальный</Tag>}</td></tr>
              <tr><td className="faint">Версия промпта</td><td>{draft.v}</td></tr>
              <tr><td className="faint">Статус</td><td>{draft.ok ? "проверен" : "не проверен"}</td></tr>
              <tr><td className="faint">ID</td><td>{draft.id}</td></tr>
            </tbody></table>
            <div className="row center" style={{ marginTop: 12 }}><Check on={draft.ok} onClick={() => patch("ok", !draft.ok)} label="Статус проверки" /><span>Пример проверен</span></div>
            <Btn sm variant="ghost" style={{ marginTop: 12 }} onClick={() => setShowHistory(!showHistory)}>История изменений {showHistory ? "↑" : "↓"}</Btn>
          </Box>
          {showHistory && <Box label="Последние действия">{store.state.history.filter((item) => !item.id || item.id === draft.id).slice(0, 8).map((item, i) => <p key={i} className="history-item"><b>{item.action}</b><br /><span>{new Date(item.at).toLocaleString("ru-RU")} {item.details}</span></p>)}</Box>}
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { ScreenOverview, ScreenImport, ScreenTable, ScreenAnnotate });
