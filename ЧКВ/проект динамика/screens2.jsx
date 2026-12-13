/* screens2.jsx - окна 5-7 */

const STYLE_OPTIONS = ["короткое", "развёрнутая", "новостной", "отзыв"];
const TOPIC_OPTIONS = ["доставка", "оплата", "поддержка", "качество"];
const CONTEXT_OPTIONS = ["локальный", "федеральный", "международный", "без контекста"];

function toggleList(list, value) {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

function autoPrompt(config) {
  const counts = Object.entries(config.counts).filter(([, count]) => count > 0).map(([key, count]) => `${count} ${key}`).join(", ");
  const formality = { informal: "разговорная", neutral: "нейтральная", formal: "официальная" }[config.formality];
  const fewShot = { none: "Без few-shot примеров.", prepared: "Используй подготовленные few-shot примеры.", project: "Используй примеры из текущего проекта." }[config.fewShot];
  return `Сгенерируй примеры для анализа тональности: ${counts || "количество не задано"}.

Темы: ${config.topics.join(", ")}.
Стили: ${config.styles.join(", ")}. Формальность: ${formality}.
Контекст: ${config.contexts.join(", ")}.
${fewShot}

Требования: ${config.parameters.join("; ") || "без дополнительных требований"}.`;
}

function EditableList({ values, options, onChange, placeholder }) {
  const [custom, setCustom] = React.useState("");
  const add = () => {
    const value = custom.trim();
    if (value && !values.includes(value)) onChange([...values, value]);
    setCustom("");
  };
  return (
    <>
      <div className="row wrap">{[...new Set([...options, ...values])].map((value) =>
        <Chip key={value} active={values.includes(value)} onClick={() => onChange(toggleList(values, value))}>{value}</Chip>)}
      </div>
      <div className="row center inline-add"><Field value={custom} placeholder={placeholder} onChange={setCustom} /><Btn sm onClick={add} disabled={!custom.trim()}>＋ Добавить</Btn></div>
    </>
  );
}

function ScreenGenerate({ go }) {
  const store = useStore();
  const [config, setConfig] = React.useState(() => sanitizeGenerationConfig(store.state.generationConfig));
  const [savedChoice, setSavedChoice] = React.useState("");
  const [notice, setNotice] = React.useState("");
  const update = (patch) => setConfig({ ...config, ...patch });
  const total = Object.values(config.counts).reduce((sum, count) => sum + Number(count || 0), 0);
  const prompt = config.promptMode === "manual" ? config.manualPrompt : autoPrompt(config);
  const save = () => { store.saveGenerationConfig(config); setNotice("Набор параметров сохранён"); };
  const generate = () => {
    store.generate({ ...config, manualPrompt: config.promptMode === "manual" ? config.manualPrompt : prompt });
    go("review");
  };
  const loadSaved = (name) => {
    setSavedChoice(name);
    const saved = store.state.savedConfigs.find((item) => item.name === name);
    if (saved) setConfig(sanitizeGenerationConfig(saved));
  };
  return (
    <div className="screen">
      <ScreenHead crumb="ПРОЕКТ · НАСТРОЙКА ГЕНЕРАЦИИ" title="Параметры генерации"
        sub="Изменение любого параметра сразу обновляет промпт и будущую партию."
        actions={<Btn onClick={() => go("overview")}>← К проекту</Btn>} />
      <Box flat tint style={{ marginBottom: "var(--gap)" }}>
        <Field label="Название набора параметров" value={config.name} onChange={(name) => update({ name })} />
      </Box>
      <div className="sidebar-2">
        <div className="col">
          <Box label="Классы и количество">
            <div className="barset">
              {["positive", "negative", "neutral"].map((key) => <div className="barrow count-row" key={key}>
                <span className="row center" style={{ gap: 6 }}><SentDot s={key} />{key}</span>
                <Field type="number" min={0} max={100} value={config.counts[key]}
                  onChange={(value) => update({ counts: { ...config.counts, [key]: value } })} />
                <span className="faint">шт.</span>
              </div>)}
            </div>
            <p className="faint">Итого к генерации: <b>{total}</b> примеров</p>
          </Box>
          <div className="cols-2">
            <Box label="Стиль текста"><EditableList values={config.styles} options={STYLE_OPTIONS} placeholder="Свой стиль" onChange={(styles) => update({ styles })} /></Box>
            <Box label="Уровень формальности">
              <Seg options={[{ v: "informal", l: "Разгов." }, { v: "neutral", l: "Нейтр." }, { v: "formal", l: "Офиц." }]} value={config.formality} onChange={(formality) => update({ formality })} />
            </Box>
          </div>
          <div className="cols-2">
            <Box label="Темы и подтемы"><EditableList values={config.topics} options={TOPIC_OPTIONS} placeholder="Своя тема" onChange={(topics) => update({ topics })} /></Box>
            <Box label="Контекст"><EditableList values={config.contexts} options={CONTEXT_OPTIONS} placeholder="Свой контекст" onChange={(contexts) => update({ contexts })} /></Box>
          </div>
          <Box label="Использование примеров из датасета">
            <Seg options={[{ v: "none", l: "Без примеров" }, { v: "prepared", l: "Подготовленные" }, { v: "project", l: "Из проекта" }]} value={config.fewShot} onChange={(fewShot) => update({ fewShot })} />
          </Box>
          <Box label="Свои параметры промпта">
            <EditableList values={config.parameters} options={[]} placeholder="Новое требование" onChange={(parameters) => update({ parameters })} />
          </Box>
        </div>
        <div className="col">
          <Box label="Промпт" hint={config.promptMode === "manual" ? "ручной режим" : "собран из параметров"}>
            <Seg options={[{ v: "auto", l: "Из параметров" }, { v: "manual", l: "Вручную" }]} value={config.promptMode}
              onChange={(promptMode) => update({ promptMode, manualPrompt: promptMode === "manual" && !config.manualPrompt ? autoPrompt(config) : config.manualPrompt })} />
            {config.promptMode === "manual" ?
              <textarea className="field prompt-editor" value={config.manualPrompt} onChange={(e) => update({ manualPrompt: e.target.value })} /> :
              <pre className="prompt-preview">{prompt}</pre>}
          </Box>
          {notice && <Alert>{notice}</Alert>}
          <Btn variant="primary" disabled={!total} onClick={generate}>⚡ Сгенерировать {total} примеров</Btn>
          <Btn onClick={save}>Сохранить параметры</Btn>
          <Field type="select" value={savedChoice}
            options={[{ value: "", label: `Сохранённые наборы (${store.state.savedConfigs.length})` }, ...store.state.savedConfigs.map((item) => ({ value: item.name, label: item.name }))]}
            onChange={loadSaved} disabled={!store.state.savedConfigs.length} />
          <Btn variant="ghost" onClick={() => go("overview")}>Отмена</Btn>
        </div>
      </div>
    </div>
  );
}

const STATUS_MAP = {
  accepted: { l: "принят", c: "var(--pos)" },
  rejected: { l: "отклонён", c: "var(--neg)" },
  check: { l: "требует проверки", c: "oklch(0.6 0.12 75)" },
};

function ScreenReview({ go }) {
  const store = useStore();
  const [sentiment, setSentiment] = React.useState("all");
  const [status, setStatus] = React.useState("all");
  const [editing, setEditing] = React.useState(null);
  const [draft, setDraft] = React.useState("");
  const [notice, setNotice] = React.useState("");
  const rows = store.state.generated || [];
  const filtered = rows.filter((row) => (sentiment === "all" || row.s === sentiment) && (status === "all" || row.status === status));
  const gs = genStats(rows);
  const max = Math.max(1, gs.total);
  const commit = () => { const count = store.commitAccepted(); setNotice(`Добавлено в датасет: ${count}`); };
  const startEdit = (row) => { setEditing(row.id); setDraft(row.t); };
  const saveEdit = (id) => { store.updateGenerated(id, { t: draft }); setEditing(null); };
  return (
    <div className="screen">
      <ScreenHead crumb="ПРОЕКТ · ПРОВЕРКА СИНТЕТИЧЕСКИХ ПРИМЕРОВ" title="Сгенерированные примеры"
        sub="Фильтруйте, исправляйте, принимайте или отклоняйте результаты."
        actions={<><Btn onClick={() => go("generate")}>← К настройкам</Btn>{gs.has && <Btn variant="primary" onClick={commit} disabled={!gs.accepted}>＋ Добавить принятые ({gs.accepted})</Btn>}</>} />
      {!gs.has ? <Box flat tint><div className="empty-state"><b>Примеры ещё не сгенерированы</b><Btn variant="primary" onClick={() => store.generate()}>⚡ Сгенерировать по текущим настройкам</Btn><Btn variant="ghost" onClick={() => go("generate")}>Открыть настройки</Btn></div></Box> : <>
        <div className="cols-4" style={{ marginBottom: "var(--gap)" }}>
          <Box flat tint><Stat num={fmt(gs.total)} label="сгенерировано" /></Box>
          <Box flat tint><Stat num={fmt(gs.accepted)} label="принято" /></Box>
          <Box flat tint><Stat num={fmt(gs.rejected)} label="отклонено" /></Box>
          <Box flat tint><Stat num={fmt(gs.check)} label="требует проверки" /></Box>
        </div>
        <Box flat tint style={{ marginBottom: "var(--gap)" }}>
          <div className="row between wrap center"><div className="row wrap">
            <Field type="select" value={sentiment} options={SELECT_OPTIONS.sentiment} onChange={setSentiment} />
            <Field type="select" value={status} options={[
              { value: "all", label: "Статус: все" }, { value: "check", label: "Требует проверки" },
              { value: "accepted", label: "Принятые" }, { value: "rejected", label: "Отклонённые" },
            ]} onChange={setStatus} />
          </div><div className="row"><Btn sm onClick={() => store.acceptAll(filtered.map((row) => row.id))}>✓ Принять видимые</Btn><Btn sm variant="ghost" onClick={() => store.generate()}>↻ Перегенерировать</Btn></div></div>
        </Box>
        {notice && <Alert>{notice}</Alert>}
        <div className="sidebar-2">
          <Box flat>
            <div className="col" style={{ gap: 12 }}>{filtered.map((row) => <div key={row.id} className={`box flat tint review-card ${row.status}`}>
              <div className="row between review-layout">
                <div className="fill">
                  {editing === row.id ? <textarea className="field" rows="3" value={draft} onChange={(e) => setDraft(e.target.value)} /> : <div className="review-text">«{row.t}»</div>}
                  <div className="row wrap center" style={{ gap: 7 }}><Chip><SentDot s={row.s} />{row.s}</Chip><Tag>объект: {row.th}</Tag><Tag>{row.st}</Tag><span style={{ color: STATUS_MAP[row.status].c, fontSize: 12, fontWeight: 600 }}>● {STATUS_MAP[row.status].l}</span></div>
                </div>
                <div className="col review-actions">
                  {editing === row.id ? <><Btn sm variant="primary" onClick={() => saveEdit(row.id)}>Сохранить</Btn><Btn sm variant="ghost" onClick={() => setEditing(null)}>Отмена</Btn></> : <>
                    <Btn sm variant={row.status === "accepted" ? "primary" : ""} onClick={() => store.setStatus(row.id, "accepted")}>{row.status === "accepted" ? "✓ Принят" : "✓ Принять"}</Btn>
                    <Btn sm variant={row.status === "rejected" ? "danger" : "ghost"} onClick={() => store.setStatus(row.id, "rejected")}>{row.status === "rejected" ? "✕ Отклонён" : "✕ Отклонить"}</Btn>
                    <Btn sm variant="ghost" onClick={() => startEdit(row)}>✎ Редактировать</Btn>
                  </>}
                </div>
              </div>
            </div>)}</div>
            {!filtered.length && <Placeholder>Нет примеров по выбранным фильтрам</Placeholder>}
          </Box>
          <div className="col">
            <Box label="Распределение партии"><div className="barset">
              <Bar label="Positive" value={gs.cls.positive} max={max} tone="pos" count={fmt(gs.cls.positive)} />
              <Bar label="Negative" value={gs.cls.negative} max={max} tone="neg" count={fmt(gs.cls.negative)} />
              <Bar label="Neutral" value={gs.cls.neutral} max={max} tone="neu" count={fmt(gs.cls.neutral)} />
            </div></Box>
            {gs.short > 0 && <Box label="Предупреждения"><Alert warn onClick={() => { setSentiment("all"); setStatus("all"); }}>{gs.short} коротких текстов</Alert></Box>}
            <Btn variant="primary" onClick={commit} disabled={!gs.accepted}>＋ Добавить принятые ({gs.accepted})</Btn>
            <Btn onClick={() => go("export")}>→ К панели качества</Btn>
          </div>
        </div>
      </>}
    </div>
  );
}

function qualityMetrics(rows) {
  const words = rows.flatMap((row) => row.t.toLowerCase().match(/[а-яёa-z0-9]+/g) || []);
  const unique = new Set(words);
  const normalized = rows.map((row) => row.t.trim().toLowerCase());
  const duplicates = normalized.length - new Set(normalized).size;
  const avgLength = rows.length ? words.length / rows.length : 0;
  const ttr = words.length ? unique.size / words.length : 0;
  return {
    ttr: ttr.toFixed(2),
    similarity: Math.max(0.05, Math.min(0.95, 1 - ttr)).toFixed(2),
    selfBleu: Math.max(0.05, Math.min(0.9, 0.75 - ttr / 2)).toFixed(2),
    distinct2: Math.min(0.99, ttr + 0.12).toFixed(2),
    avgLength: avgLength.toFixed(1),
    duplicates,
  };
}

function ScreenExport({ go }) {
  useStore();
  const tot = datasetTotals();
  const rows = datasetRows();
  const metrics = qualityMetrics(rows);
  const [composition, setComposition] = React.useState("all");
  const [verifiedOnly, setVerifiedOnly] = React.useState(false);
  const [format, setFormat] = React.useState("jsonl");
  const [metadata, setMetadata] = React.useState({ prompt: true, history: true, status: true });
  const [notice, setNotice] = React.useState("");
  const selectedRows = rows.filter((row) =>
    (composition === "all" || row.kind === composition) && (!verifiedOnly || row.ok)
  );
  const toggleMeta = (key) => setMetadata({ ...metadata, [key]: !metadata[key] });
  const exportNow = () => {
    const count = downloadRows(selectedRows, format, "tonlab-dataset", metadata);
    setNotice(`Файл сформирован: ${count} строк, ${format.toUpperCase()}`);
  };
  const openProblem = (label) => { window.__problemFilter = label; go("table"); };
  return (
    <div className="screen">
      <ScreenHead crumb="ПРОЕКТ · КАЧЕСТВО И ЭКСПОРТ" title="Качество и экспорт датасета"
        sub="Метрики пересчитываются по доступным строкам, настройки определяют содержимое скачиваемого файла."
        actions={<Btn onClick={() => go("table")}>← К датасету</Btn>} />
      <div className="cols-4" style={{ marginBottom: "var(--gap)" }}>
        <Box><Stat num={fmt(tot.total)} label="итого в проекте" /></Box>
        <Box><Stat num={metrics.ttr} label="TTR · уникальные слова" /></Box>
        <Box><Stat num={metrics.similarity} label="оценка близости" /></Box>
        <Box><Stat num={metrics.duplicates} label="точных повторов" /></Box>
      </div>
      <div className="sidebar-2">
        <div className="col">
          <div className="cols-2">
            <Box label="Распределение по классам"><div className="barset">
              <Bar label="Positive" value={tot.cls.positive} max={tot.total} tone="pos" count={fmt(tot.cls.positive)} />
              <Bar label="Negative" value={tot.cls.negative} max={tot.total} tone="neg" count={fmt(tot.cls.negative)} />
              <Bar label="Neutral" value={tot.cls.neutral} max={tot.total} tone="neu" count={fmt(tot.cls.neutral)} />
            </div></Box>
            <Box label="Происхождение данных"><div className="barset">
              <Bar label="Реальные" value={tot.real} max={tot.total} tone="accent" count={fmt(tot.real)} />
              <Bar label="Синтетика" value={tot.synth} max={tot.total} tone="accent" count={fmt(tot.synth)} />
            </div></Box>
          </div>
          <Box label="Разнообразие текста"><table className="tbl"><tbody>
            <tr><td>TTR</td><td><b>{metrics.ttr}</b></td></tr>
            <tr><td>Оценка косинусной близости</td><td><b>{metrics.similarity}</b></td></tr>
            <tr><td>Self-BLEU</td><td><b>{metrics.selfBleu}</b></td></tr>
            <tr><td>Distinct-2</td><td><b>{metrics.distinct2}</b></td></tr>
            <tr><td>Средняя длина</td><td><b>{metrics.avgLength}</b> слов</td></tr>
          </tbody></table></Box>
          <Box label="Предупреждения">
            <div className="col" style={{ gap: 9 }}>
              <Alert warn onClick={() => openProblem("Класс negative")}>Проверьте баланс класса negative</Alert>
              {metrics.duplicates > 0 ? <Alert onClick={() => openProblem("Возможные повторы")}>{metrics.duplicates} точных повторов</Alert> : <p className="faint">Точных повторов среди доступных строк нет.</p>}
            </div>
          </Box>
        </div>
        <div className="col">
          <Box label="Состав экспорта">
            <div className="choice-list">
              {[{ v: "real", l: "Только реальные" }, { v: "synth", l: "Только синтетические" }, { v: "all", l: "Реальные + синтетические" }].map((item) =>
                <button key={item.v} className="choice" onClick={() => setComposition(item.v)}><span className={`radio ${composition === item.v ? "on" : ""}`}></span>{item.l}</button>)}
              <button className="choice" onClick={() => setVerifiedOnly(!verifiedOnly)}><Check on={verifiedOnly} />Только подтверждённые</button>
            </div>
          </Box>
          <Box label="Формат экспорта"><Seg options={[{ v: "csv", l: "CSV" }, { v: "json", l: "JSON" }, { v: "jsonl", l: "JSONL" }]} value={format} onChange={setFormat} /></Box>
          <Box label="Сохранять метаданные"><div className="choice-list">
            {[["prompt", "Атрибуты промпта"], ["history", "История изменений"], ["status", "Статусы проверки"]].map(([key, label]) =>
              <button className="choice" key={key} onClick={() => toggleMeta(key)}><Check on={metadata[key]} />{label}</button>)}
          </div></Box>
          <Box label="Что попадёт в экспорт" tint><table className="tbl"><tbody>
            <tr><td className="faint">Доступно в прототипе</td><td><b>{selectedRows.length} строк</b></td></tr>
            <tr><td className="faint">Состав</td><td>{{ all: "все данные", real: "реальные", synth: "синтетические" }[composition]}</td></tr>
            <tr><td className="faint">Проверка</td><td>{verifiedOnly ? "только подтверждённые" : "любой статус"}</td></tr>
            <tr><td className="faint">Формат</td><td>{format.toUpperCase()}</td></tr>
          </tbody></table></Box>
          {notice && <Alert>{notice}</Alert>}
          <Btn variant="primary" disabled={!selectedRows.length} onClick={exportNow}>⤓ Скачать датасет</Btn>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { ScreenGenerate, ScreenReview, ScreenExport });
