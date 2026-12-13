/* screens2.jsx — Окна 5-7 */

/* ===== Окно 5. Настройка параметров генерации ===== */
const PROMPT_TEXT = `Сгенерируй {count} отзывов с тональностью «negative» о теме «оплата» в новостном стиле, нейтральная формальность, федеральный контекст.

Требования: 1–3 предложения, без эмодзи, упоминать объект оценки.

Примеры (few-shot):
— «…»
— «…»`;
function ScreenGenerate({ go }) {
  const { dataset, hasImported, addGenerated, flash } = useDemo();
  const [manual, setManual] = React.useState(false);
  const [mode, setMode] = React.useState("adv");
  const [formality, setFormality] = React.useState("n");
  const [exampleMode, setExampleMode] = React.useState("proj");
  const [counts, setCounts] = React.useState({ positive: 2, negative: 6, neutral: 3 });
  const [styles, setStyles] = React.useState(["новостной"]);
  const [topics, setTopics] = React.useState(["оплата", "доставка"]);
  const [context, setContext] = React.useState("федеральный");
  const total = Object.values(counts).reduce((sum, value) => sum + Number(value || 0), 0);
  const toggleList = (value, list, setList) => setList(list.includes(value) ? list.filter((item) => item !== value) : [...list, value]);
  const prompt = `Сгенерируй ${total} отзывов. Классы: positive — ${counts.positive}, negative — ${counts.negative}, neutral — ${counts.neutral}. Темы: ${topics.join(", ") || "общая"}. Стиль: ${styles.join(", ") || "отзыв"}. Контекст: ${context}.`;
  const runGeneration = () => {
    addGenerated({ counts, topics, styles, manual });
    go("review");
  };
  if (!hasImported || !dataset.length) {
    return (
      <div className="screen">
        <ScreenHead crumb="ПРОЕКТ · НАСТРОЙКА ГЕНЕРАЦИИ" title="Параметры генерации" sub="Для настройки нужны исходные примеры." />
        <EmptyDatasetState go={go} />
      </div>
    );
  }
  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · НАСТРОЙКА ГЕНЕРАЦИИ"
        title="Параметры генерации"
        sub="Соберите набор параметров — система сама сформирует промпты, без ручного написания каждого запроса."
        actions={<Btn onClick={() => go("overview")}>← К проекту</Btn>}
      />

      <Box flat tint style={{ marginBottom: "var(--gap)" }}>
        <div className="row between wrap center">
          <Field label="Название набора параметров" value="Балансировка negative · отзывы" style={{ minWidth: 320, flex: 1 }} />
          <div>
            <div className="field-label">Режим настройки</div>
            <Seg options={[{v:"simple",l:"Простой"},{v:"adv",l:"Расширенный"}]} value={mode} onChange={setMode} />
          </div>
        </div>
      </Box>

      <div className="sidebar-2">
        <div className="col">
          <Box label="Классы и количество">
            <div className="barset">
              {["positive", "negative", "neutral"].map((label) => (
                <div className="barrow" key={label}>
                  <span className="row center" style={{gap:6}}><span className={`dot ${label.slice(0, 3)}`}></span>{label}</span>
                  <input className="field compact-input" type="number" min="0" max="99" value={counts[label]} onChange={(event) => setCounts({ ...counts, [label]: event.target.value })} />
                  <span></span>
                </div>
              ))}
            </div>
            <p className="faint" style={{fontSize:12, marginBottom:0, marginTop:10}}>Итого по параметрам: {total} · в демо будет подставлено 6 примеров</p>
          </Box>

          <div className="cols-2">
            <Box label="Стиль текста">
              <div className="row wrap">
                {["короткое", "развёрнутое", "новостной", "отзыв"].map((item) => <Chip key={item} active={styles.includes(item)} onClick={() => toggleList(item, styles, setStyles)}>{item}</Chip>)}
              </div>
            </Box>
            <Box label="Уровень формальности">
              <Seg options={[{v:"i",l:"Разгов."},{v:"n",l:"Нейтр."},{v:"f",l:"Офиц."}]} value={formality} onChange={setFormality} />
            </Box>
          </div>

          <div className="cols-2">
            <Box label="Темы и подтемы">
              <div className="row wrap">
                {["доставка", "оплата", "поддержка", "качество"].map((item) => <Chip key={item} active={topics.includes(item)} onClick={() => toggleList(item, topics, setTopics)}>{item}</Chip>)}
              </div>
            </Box>
            <Box label="Контекст">
              <div className="row wrap">
                {["локальный", "федеральный", "международный", "без контекста"].map((item) => <Chip key={item} active={context === item} onClick={() => setContext(item)}>{item}</Chip>)}
              </div>
            </Box>
          </div>

          <Box label="Использование примеров из датасета">
            <Seg options={[{v:"no",l:"Без примеров"},{v:"prep",l:"Подготовленные"},{v:"proj",l:"Из проекта"}]} value={exampleMode} onChange={setExampleMode} />
            <p className="faint" style={{fontSize:12, marginBottom:0, marginTop:10}}>{exampleMode === "no" ? "Примеры не используются" : "Будут использованы встроенные демонстрационные примеры"}</p>
          </Box>
        </div>

        <div className="col">
          <Box label="Промпт" hint={manual ? "ручной режим" : "сборка из параметров"}>
            <div className="row between center" style={{ marginBottom: 10 }}>
              <Seg options={[{v:"auto",l:"Из параметров"},{v:"manual",l:"Вручную"}]} value={manual ? "manual" : "auto"} onChange={(v) => setManual(v === "manual")} />
              {!manual && <Btn sm variant="ghost" onClick={() => setManual(true)}>✎ Редактировать вручную</Btn>}
            </div>
            {manual ? (
              <>
                <textarea className="field" defaultValue={PROMPT_TEXT}
                  style={{ minHeight: 220, fontFamily: "ui-monospace, Menlo, monospace", fontSize: 13, lineHeight: 1.6, resize: "vertical" }} />
                <p className="faint" style={{ fontSize: 11.5, marginBottom: 0, marginTop: 8 }}>
                  Ручные правки сохранятся как новая версия промпта (v4). Переменные в фигурных скобках, напр. {"{count}"}, подставляются при запуске.
                </p>
              </>
            ) : (
              <Placeholder style={{ minHeight: 220, alignItems: "flex-start", justifyContent: "flex-start", textAlign: "left", lineHeight: 1.6 }}>
                {prompt}{"\n\n"}Режим примеров: {exampleMode}. Формальность: {formality}.
              </Placeholder>
            )}
          </Box>
          <div className="col" style={{ gap: 10 }}>
            <Btn variant="primary" disabled={!total} onClick={runGeneration}>⚡ Подставить примеры</Btn>
            <Btn onClick={() => flash("Набор параметров сохранён в текущей сессии")}>Сохранить параметры</Btn>
            <Btn variant="ghost">Сохранённые наборы (4) ▾</Btn>
            <Btn variant="ghost" onClick={() => go("overview")}>Отмена</Btn>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ===== Окно 6. Просмотр и проверка сгенерированных примеров ===== */
const GEN_ROWS = [
  { t: "Оплата картой второй день не проходит — теряю время на ровном месте.", s: "negative", th: "оплата", st: "короткое", v: "v3", status: "check" },
  { t: "Поддержка ответила мгновенно и решила вопрос с возвратом.", s: "positive", th: "поддержка", st: "отзыв", v: "v3", status: "accepted" },
  { t: "Сервис.", s: "neutral", th: "—", st: "короткое", v: "v3", status: "rejected" },
  { t: "Доставка стала заметно быстрее после обновления логистики в регионе.", s: "positive", th: "доставка", st: "новостной", v: "v3", status: "check" },
];
const STATUS_MAP = {
  accepted: { l: "принят", c: "var(--pos)" },
  rejected: { l: "отклонён", c: "var(--neg)" },
  check: { l: "требует проверки", c: "oklch(0.6 0.12 75)" },
};
function ScreenReview({ go }) {
  const { dataset, hasImported, generated, setGenerated, addAcceptedToDataset, flash } = useDemo();
  const [statusFilter, setStatusFilter] = React.useState("all");
  const [labelFilter, setLabelFilter] = React.useState("all");
  const [editingId, setEditingId] = React.useState(null);
  const rows = generated.filter((item) =>
    (statusFilter === "all" || item.status === statusFilter) &&
    (labelFilter === "all" || item.label === labelFilter)
  );
  const countStatus = (status) => generated.filter((item) => item.status === status).length;
  const countLabel = (label) => generated.filter((item) => item.label === label).length;
  const updateGenerated = (id, patch) => setGenerated((items) => items.map((item) => item.id === id ? { ...item, ...patch } : item));
  const addAccepted = () => {
    const added = addAcceptedToDataset();
    if (added) window.setTimeout(() => go("table"), 0);
  };
  if (!hasImported || !dataset.length) {
    return (
      <div className="screen">
        <ScreenHead crumb="ПРОЕКТ · ПРОВЕРКА СИНТЕТИЧЕСКИХ ПРИМЕРОВ" title="Сгенерированные примеры" sub="Сначала импортируйте исходный набор." />
        <EmptyDatasetState go={go} />
      </div>
    );
  }
  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · ПРОВЕРКА СИНТЕТИЧЕСКИХ ПРИМЕРОВ"
        title="Сгенерированные примеры"
        sub="Просмотрите результаты и примите только качественные строки — без автодобавления в датасет."
        actions={<><Btn onClick={() => go("generate")}>← К настройкам</Btn><Btn variant="primary" onClick={addAccepted}>＋ Добавить принятые в датасет</Btn></>}
      />

      {/* статистика + фильтры */}
      <div className="cols-4" style={{ marginBottom: "var(--gap)" }}>
        <Box flat tint><Stat num={generated.length} label="подставлено" /></Box>
        <Box flat tint><Stat num={countStatus("accepted")} label="принято" /></Box>
        <Box flat tint><Stat num={countStatus("rejected")} label="отклонено" /></Box>
        <Box flat tint><Stat num={countStatus("check")} label="требует проверки" /></Box>
      </div>

      <Box flat tint style={{ marginBottom: "var(--gap)" }}>
        <div className="row wrap center">
          <span className="field-label" style={{ margin: 0 }}>Фильтры:</span>
          <select className="field control" value={labelFilter} onChange={(event) => setLabelFilter(event.target.value)}>
            <option value="all">Класс: все</option><option value="positive">positive</option><option value="negative">negative</option><option value="neutral">neutral</option>
          </select>
          <select className="field control" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
            <option value="all">Статус: все</option><option value="check">требует проверки</option><option value="accepted">принятые</option><option value="rejected">отклонённые</option>
          </select>
          <Btn sm variant="ghost" onClick={() => { setLabelFilter("all"); setStatusFilter("all"); }}>Сбросить</Btn>
        </div>
      </Box>

      <div className="sidebar-2">
        <Box flat>
          <div className="col" style={{ gap: 12 }}>
            {rows.map((r) => (
              <div key={r.id} className="box flat tint" style={{ padding: 14 }}>
                <div className="row between" style={{ alignItems: "flex-start", gap: 14 }}>
                  <div className="fill">
                    {editingId === r.id ? (
                      <textarea className="field" rows="3" value={r.text} onChange={(event) => updateGenerated(r.id, { text: event.target.value })} />
                    ) : (
                      <div style={{ fontSize: 15.5, lineHeight: 1.45, marginBottom: 8 }}>«{r.text}»</div>
                    )}
                    <div className="row wrap center" style={{ gap: 7 }}>
                      <span className="chip" style={{ gap: 6 }}><SentDot s={r.label} />{r.label}</span>
                      <Tag>{r.topic}</Tag><Tag>{r.style}</Tag><Tag kind="synth">{r.promptVersion}</Tag>
                      <span style={{ color: STATUS_MAP[r.status].c, fontSize: 12, fontWeight: 600 }}>● {STATUS_MAP[r.status].l}</span>
                      {r.added && <Tag kind="real">добавлен</Tag>}
                    </div>
                  </div>
                  <div className="col" style={{ gap: 6, width: 120, flexShrink: 0 }}>
                    <Btn sm onClick={() => updateGenerated(r.id, { status: "accepted" })}>✓ Принять</Btn>
                    <Btn sm variant="danger" onClick={() => updateGenerated(r.id, { status: "rejected" })}>✕ Отклонить</Btn>
                    <Btn sm variant="ghost" onClick={() => setEditingId(editingId === r.id ? null : r.id)}>{editingId === r.id ? "Готово" : "✎ Редактировать"}</Btn>
                    <Btn sm variant="ghost" onClick={() => { setGenerated((items) => items.filter((item) => item.id !== r.id)); flash("Пример удалён"); }}>Удалить</Btn>
                  </div>
                </div>
              </div>
            ))}
            {!rows.length && <div className="empty-state">Нет примеров с выбранными параметрами</div>}
          </div>
        </Box>

        <div className="col">
          <Box label="Статистика набора">
            <div className="barset">
              <Bar label="Positive" value={countLabel("positive")} max={generated.length || 1} tone="pos" count={countLabel("positive")} />
              <Bar label="Negative" value={countLabel("negative")} max={generated.length || 1} tone="neg" count={countLabel("negative")} />
              <Bar label="Neutral" value={countLabel("neutral")} max={generated.length || 1} tone="neu" count={countLabel("neutral")} />
            </div>
          </Box>
          <Box label="Предупреждения">
            <div className="col" style={{ gap: 9 }}>
              {generated.some((item) => item.text.split(/\s+/).length < 3) && <Alert warn>Есть тексты короче 3 слов</Alert>}
              <Alert>{countStatus("check")} примеров ожидают решения</Alert>
            </div>
          </Box>
          <Btn onClick={() => go("export")}>→ К панели качества</Btn>
        </div>
      </div>
    </div>
  );
}

/* ===== Окно 7. Проверка качества и экспорт ===== */
function ScreenExport({ go }) {
  const { dataset, hasImported, flash } = useDemo();
  const [scope, setScope] = React.useState("all");
  const [confirmedOnly, setConfirmedOnly] = React.useState(true);
  const [format, setFormat] = React.useState("jsonl");
  const [metadata, setMetadata] = React.useState({ prompt: true, history: false, status: true });
  const exportRows = dataset.filter((item) => {
    const scopeMatch = scope === "all" || item.kind === scope;
    return scopeMatch && (!confirmedOnly || item.verified);
  });
  const countLabel = (label) => dataset.filter((item) => item.label === label).length;
  const countKind = (kind) => dataset.filter((item) => item.kind === kind).length;
  const words = dataset.flatMap((item) => item.text.toLowerCase().match(/[а-яёa-z]+/gi) || []);
  const ttr = words.length ? new Set(words).size / words.length : 0;
  const duplicateCount = dataset.length - new Set(dataset.map((item) => item.text.trim().toLowerCase())).size;
  const toggleMetadata = (key) => setMetadata({ ...metadata, [key]: !metadata[key] });
  const download = () => {
    const normalized = exportRows.map((item) => {
      const base = { text: item.text, label: item.label, target: item.target, source: item.source };
      if (metadata.prompt) base.prompt_version = item.promptVersion;
      if (metadata.status) base.verified = item.verified;
      if (metadata.history) base.comment = item.comment || "";
      return base;
    });
    let body;
    if (format === "json") {
      body = JSON.stringify(normalized, null, 2);
    } else if (format === "jsonl") {
      body = normalized.map((item) => JSON.stringify(item)).join("\n");
    } else {
      const columns = Object.keys(normalized[0] || { text: "", label: "" });
      const quote = (value) => `"${String(value == null ? "" : value).replaceAll('"', '""')}"`;
      body = [columns.join(","), ...normalized.map((item) => columns.map((key) => quote(item[key])).join(","))].join("\n");
    }
    const blob = new Blob([body], { type: "text/plain;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `tonlab-demo.${format}`;
    link.click();
    URL.revokeObjectURL(link.href);
    flash(`Экспортировано строк: ${exportRows.length}`);
  };
  if (!hasImported || !dataset.length) {
    return (
      <div className="screen">
        <ScreenHead crumb="ПРОЕКТ · КАЧЕСТВО И ЭКСПОРТ" title="Качество и экспорт датасета" sub="Экспорт станет доступен после импорта." />
        <EmptyDatasetState go={go} />
      </div>
    );
  }
  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · КАЧЕСТВО И ЭКСПОРТ"
        title="Качество и экспорт датасета"
        sub="Оцените итоговый состав и сохраните набор вместе с данными для воспроизводимости."
        actions={<Btn onClick={() => go("table")}>← К датасету</Btn>}
      />

      <div className="cols-4" style={{ marginBottom: "var(--gap)" }}>
        <Box><Stat num={dataset.length} label="итого примеров" /></Box>
        <Box><Stat num={ttr.toFixed(2)} label="TTR · доля уникальных слов" /></Box>
        <Box><Stat num="0.31" label="cosine · косинусная близость" /></Box>
        <Box><Stat num={duplicateCount} label="точных повторов" /></Box>
      </div>

      <div className="sidebar-2">
        <div className="col">
          <div className="cols-2">
            <Box label="Распределение по классам">
              <div className="barset">
                <Bar label="Positive" value={countLabel("positive")} max={dataset.length || 1} tone="pos" count={countLabel("positive")} />
                <Bar label="Negative" value={countLabel("negative")} max={dataset.length || 1} tone="neg" count={countLabel("negative")} />
                <Bar label="Neutral" value={countLabel("neutral")} max={dataset.length || 1} tone="neu" count={countLabel("neutral")} />
              </div>
            </Box>
            <Box label="Происхождение данных">
              <div className="barset">
                <Bar label="Реальные" value={countKind("real")} max={dataset.length || 1} tone="accent" count={countKind("real")} />
                <Bar label="Проверено" value={dataset.filter((item) => item.verified).length} max={dataset.length || 1} tone="accent" count={dataset.filter((item) => item.verified).length} />
                <Bar label="Синтетика" value={countKind("synth")} max={dataset.length || 1} tone="accent" count={countKind("synth")} />
              </div>
            </Box>
          </div>

          <Box label="Разнообразие текста" hint="выше TTR и ниже близость — разнообразнее">
            <table className="tbl">
              <tbody>
                <tr><td>TTR — доля уникальных слов</td><td><b>{ttr.toFixed(2)}</b></td></tr>
                <tr><td>Cosine similarity — косинусная близость (средняя)</td><td><b>0.31</b> <span className="faint">· низкая, хорошо</span></td></tr>
                <tr><td>Self-BLEU — самоповторяемость</td><td><b>0.22</b></td></tr>
                <tr><td>Distinct-2 — доля уникальных биграмм</td><td><b>0.64</b></td></tr>
                <tr><td>Средняя длина текста</td><td><b>14.2</b> слов</td></tr>
              </tbody>
            </table>
          </Box>

          <Box label="Предупреждения по итоговому набору">
            <div className="col" style={{ gap: 9 }}>
              <Alert warn>{dataset.filter((item) => !item.verified).length} примеров ещё не подтверждены</Alert>
              <Alert>{duplicateCount ? `${duplicateCount} точных повторов найдено` : "Точные повторы не найдены"}</Alert>
            </div>
            <Btn sm variant="ghost" style={{ marginTop: 10 }} onClick={() => go("generate")}>Данных мало → к настройке генерации</Btn>
          </Box>
        </div>

        <div className="col">
          <Box label="Состав экспорта">
            <div className="col" style={{ gap: 8 }}>
              <label className="row center option-row"><input type="radio" name="scope" checked={scope === "real"} onChange={() => setScope("real")} />Только реальные</label>
              <label className="row center option-row"><input type="radio" name="scope" checked={scope === "synth"} onChange={() => setScope("synth")} />Только синтетические</label>
              <label className="row center option-row"><input type="radio" name="scope" checked={scope === "all"} onChange={() => setScope("all")} />Реальные + синтетические</label>
              <label className="row center option-row"><input type="checkbox" checked={confirmedOnly} onChange={(event) => setConfirmedOnly(event.target.checked)} />Только подтверждённые примеры</label>
            </div>
          </Box>

          <Box label="Формат экспорта">
            <Seg options={[{v:"csv",l:"CSV"},{v:"json",l:"JSON"},{v:"jsonl",l:"JSONL"}]} value={format} onChange={setFormat} />
          </Box>

          <Box label="Сохранять метаданные">
            <div className="col" style={{ gap: 8 }}>
              <label className="row center option-row"><input type="checkbox" checked={metadata.prompt} onChange={() => toggleMetadata("prompt")} />Атрибуты промпта</label>
              <label className="row center option-row"><input type="checkbox" checked={metadata.history} onChange={() => toggleMetadata("history")} />Комментарии разметчика</label>
              <label className="row center option-row"><input type="checkbox" checked={metadata.status} onChange={() => toggleMetadata("status")} />Статусы проверки</label>
            </div>
          </Box>

          <Box label="Что попадёт в экспорт" tint>
            <table className="tbl">
              <tbody>
                <tr><td className="faint">Будет экспортировано</td><td><b>{exportRows.length} строк</b></td></tr>
                <tr><td className="faint">Состав</td><td>{scope === "all" ? "реальные + синтетические" : scope === "real" ? "только реальные" : "только синтетические"}</td></tr>
                <tr><td className="faint">Проверка</td><td>{confirmedOnly ? "только подтверждённые" : "все статусы"}</td></tr>
                <tr><td className="faint">Формат</td><td>{format.toUpperCase()}</td></tr>
                <tr><td className="faint">Метаданные</td><td>{Object.values(metadata).filter(Boolean).length} группы</td></tr>
              </tbody>
            </table>
          </Box>

          <Btn variant="primary" disabled={!exportRows.length} onClick={download}>⤓ Скачать датасет</Btn>
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { ScreenGenerate, ScreenReview, ScreenExport });
