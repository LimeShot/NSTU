/* screens1.jsx — Окна 1-4 */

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
  const { dataset, hasImported } = useDemo();
  const openProblem = (label) => { window.__problemFilter = label; go("table"); };
  const realCount = dataset.filter((item) => item.kind === "real").length;
  const synthCount = dataset.length - realCount;
  const verifiedCount = dataset.filter((item) => item.verified).length;
  const labelCount = (label) => dataset.filter((item) => item.label === label).length;
  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · ОБЗОР"
        title={hasImported ? "Демонстрационный набор отзывов" : "Новый проект анализа тональности"}
        sub={hasImported ? "Заготовленный набор импортирован: можно фильтровать, размечать и дополнять его синтетикой." : "Проект создан, но данных пока нет. Начните с демонстрационного импорта."}
        actions={hasImported
          ? <><Btn onClick={() => go("table")}>Открыть датасет</Btn><Btn variant="primary" onClick={() => go("generate")}>Настроить генерацию</Btn></>
          : <Btn variant="primary" onClick={() => go("import")}>Импортировать данные</Btn>}
      />

      {/* назначение продукта */}
      <Box label="Назначение" tint style={{ marginBottom: "var(--gap)" }}>
        <p className="lead">
          Инструмент готовит и генерирует <b>синтетические данные для анализа тональности</b> русскоязычных
          текстов. В прототипе импорт не читает внешний файл: после подтверждения подставляется заготовленный набор. Затем вы проверяете и исправляете разметку,
          настраиваете управляемую генерацию синтетических примеров и экспортируете
          итоговый набор — вместе с метаданными для воспроизводимости.
        </p>
      </Box>

      {/* схема основного сценария */}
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

      {!hasImported ? (
        <EmptyDatasetState go={go} text="В проекте нет строк. На следующем экране можно выбрать заготовленный файл и подтвердить его импорт." />
      ) : (
        <>
          <div className="cols-4" style={{ marginBottom: "var(--gap)" }}>
            <Box><Stat num={dataset.length} label="всего примеров" /></Box>
            <Box><Stat num={realCount} label="реальные" /></Box>
            <Box><Stat num={synthCount} label="синтетические" /></Box>
            <Box><Stat num={`${verifiedCount} / ${dataset.length - verifiedCount}`} label="проверено / не проверено" /></Box>
          </div>

          <div className="sidebar-2">
            <div className="col">
              <Box label="Распределение по классам" hint="positive · negative · neutral">
                <div className="barset">
                  <Bar label="Positive" value={labelCount("positive")} max={dataset.length} tone="pos" count={labelCount("positive")} />
                  <Bar label="Negative" value={labelCount("negative")} max={dataset.length} tone="neg" count={labelCount("negative")} />
                  <Bar label="Neutral" value={labelCount("neutral")} max={dataset.length} tone="neu" count={labelCount("neutral")} />
                </div>
              </Box>
              <Box label="Тип задачи">
                <div className="row wrap center"><Chip active>Анализ тональности текста</Chip><span className="faint">3 класса · разметка по объекту: вкл.</span></div>
              </Box>
            </div>
            <Box label="Предупреждения" hint="нажмите, чтобы открыть строки">
              <div className="col" style={{ gap: 10 }}>
                <div className="alert warn click" onClick={() => openProblem("Непроверенные примеры")}><span className="ic">▲</span><div>Ожидают проверки — <b>{dataset.length - verifiedCount} строк</b></div><span className="go">Показать →</span></div>
                <div className="alert click" onClick={() => openProblem("Класс negative")}><span className="ic">●</span><div>Класс negative — <b>{labelCount("negative")} строк</b></div><span className="go">Показать →</span></div>
              </div>
            </Box>
          </div>
          <Box label="Быстрые действия" style={{ marginTop: "var(--gap)" }} tint>
            <div className="row wrap">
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

/* ===== Окно 2. Демонстрационный импорт ===== */
function ScreenImport({ go }) {
  const { hasImported, importDemoDataset } = useDemo();
  const [prepared, setPrepared] = React.useState(hasImported);
  const confirmImport = () => {
    importDemoDataset();
    go("table");
  };
  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · ИМПОРТ ДАННЫХ"
        title="Импорт датасета"
        sub="Внешний файл не читается: прототип подставит заранее подготовленный набор отзывов."
        actions={<Btn onClick={() => go("overview")}>← К проекту</Btn>}
      />
      <div className="sidebar-l">
        <Box label="Источник данных">
          <div className={`dropzone ${prepared ? "ready" : ""}`}>
            <div className="big">{prepared ? "reviews_demo.csv" : "Заготовленный CSV"}</div>
            <p className="faint">{prepared ? "12 строк · 3 класса · данные готовы" : "Имитирует выбор локального файла"}</p>
            <Btn variant={prepared ? "" : "primary"} onClick={() => setPrepared(true)}>
              {prepared ? "Выбрать заново" : "Подставить файл"}
            </Btn>
          </div>
          <p className="faint" style={{ fontSize: 12, marginBottom: 0 }}>Формат: CSV · кодировка UTF-8 · разделитель: запятая</p>
        </Box>
        <div className="col">
          <Box label="Сопоставление полей" hint={prepared ? "готово" : "появится после выбора"}>
            {prepared ? (
              <table className="tbl">
                <thead><tr><th>Колонка</th><th></th><th>Поле системы</th></tr></thead>
                <tbody>
                  <tr><td><Tag>review_text</Tag></td><td>→</td><td>text</td></tr>
                  <tr><td><Tag>sentiment</Tag></td><td>→</td><td>label</td></tr>
                  <tr><td><Tag>object</Tag></td><td>→</td><td>target</td></tr>
                  <tr><td><Tag>channel</Tag></td><td>→</td><td>source</td></tr>
                </tbody>
              </table>
            ) : <Placeholder>Сначала подставьте заготовленный файл</Placeholder>}
          </Box>
          <Box label="Предпросмотр" hint="первые 3 строки">
            {prepared ? (
              <table className="tbl">
                <thead><tr><th>Текст</th><th>Метка</th><th>Объект</th></tr></thead>
                <tbody>
                  <tr><td>Доставка пришла на день раньше…</td><td>positive</td><td>доставка</td></tr>
                  <tr><td>Приложение постоянно вылетает…</td><td>negative</td><td>приложение</td></tr>
                  <tr><td>Цена средняя, ничего особенного.</td><td>neutral</td><td>цена</td></tr>
                </tbody>
              </table>
            ) : <Placeholder>Предпросмотр пока недоступен</Placeholder>}
          </Box>
          <div className="row between">
            <Btn variant="ghost" onClick={() => go("overview")}>Отмена</Btn>
            <Btn variant="primary" disabled={!prepared} onClick={confirmImport}>{hasImported ? "Импортировать заново" : "Подтвердить импорт"}</Btn>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ===== Окно 3. Датасет ===== */
function ScreenTable({ go }) {
  const {
    dataset,
    hasImported,
    selectedIds,
    setSelectedIds,
    setActiveId,
    toggleSelected,
    updateRecord,
    removeRecords,
    flash,
  } = useDemo();
  const [filter, setFilter] = React.useState(window.__problemFilter || null);
  const [query, setQuery] = React.useState("");
  const [label, setLabel] = React.useState("all");
  const [kind, setKind] = React.useState("all");
  const [status, setStatus] = React.useState("all");
  const clearFilter = () => { window.__problemFilter = null; setFilter(null); };
  const visibleRows = dataset.filter((row) => {
    const matchesQuery = row.text.toLowerCase().includes(query.trim().toLowerCase());
    const matchesLabel = label === "all" || row.label === label;
    const matchesKind = kind === "all" || row.kind === kind;
    const matchesStatus = status === "all" || (status === "verified" ? row.verified : !row.verified);
    const matchesProblem = !filter ||
      (filter === "Непроверенные примеры" && !row.verified) ||
      (filter === "Класс negative" && row.label === "negative");
    return matchesQuery && matchesLabel && matchesKind && matchesStatus && matchesProblem;
  });
  const visibleSelected = visibleRows.filter((row) => selectedIds.includes(row.id));
  const allVisibleSelected = visibleRows.length > 0 && visibleSelected.length === visibleRows.length;
  const openRow = (id) => { setActiveId(id); go("annotate"); };
  const markSelected = () => {
    selectedIds.forEach((id) => updateRecord(id, { verified: true }));
    flash(`Отмечено проверенными: ${selectedIds.length}`);
  };
  const deleteSelected = () => {
    removeRecords(selectedIds);
    flash(`Удалено строк: ${selectedIds.length}`);
  };
  if (!hasImported) {
    return (
      <div className="screen">
        <ScreenHead crumb="ПРОЕКТ · ДАТАСЕТ" title="Датасет" sub="Данные появятся после подтверждения импорта." />
        <EmptyDatasetState go={go} />
      </div>
    );
  }
  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · ДАТАСЕТ"
        title="Датасет"
        sub="Поиск, фильтрация и открытие отдельных примеров для проверки и редактирования."
        actions={<Btn variant="primary" onClick={() => go("annotate")}>→ К ручной разметке</Btn>}
      />

      {/* плашка активного фильтра (после перехода из предупреждений) */}
      {filter && (
        <div className="filter-banner">
          <span className="ic" style={{ fontWeight: 700, color: "var(--accent)" }}>⚲</span>
          <div>Показаны строки с проблемой: <b>{filter}</b> · найдено {visibleRows.length} строк</div>
          <button className="reset" onClick={clearFilter}>Сбросить фильтр</button>
        </div>
      )}

      {/* поиск + фильтры */}
      <Box flat tint style={{ marginBottom: "var(--gap)" }}>
        <div className="row wrap center">
          <input className="field fill" style={{ minWidth: 240 }} value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Поиск по тексту…" />
          <select className="field control" value={label} onChange={(event) => setLabel(event.target.value)}>
            <option value="all">Класс: все</option><option value="positive">positive</option><option value="negative">negative</option><option value="neutral">neutral</option>
          </select>
          <select className="field control" value={kind} onChange={(event) => setKind(event.target.value)}>
            <option value="all">Тип: все</option><option value="real">реальные</option><option value="synth">синтетические</option>
          </select>
          <select className="field control" value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="all">Статус: все</option><option value="verified">проверенные</option><option value="pending">не проверенные</option>
          </select>
        </div>
      </Box>

      <Box flat>
        <div className="row between center" style={{ marginBottom: 10 }}>
          <span className="annot">Выбрано: {selectedIds.length}</span>
          <div className="row wrap">
            <Btn sm disabled={!selectedIds.length} onClick={() => openRow(selectedIds[0])}>Открыть</Btn>
            <Btn sm disabled={!selectedIds.length} onClick={markSelected}>Отметить проверенными</Btn>
            <Btn sm variant="danger" disabled={!selectedIds.length} onClick={deleteSelected}>Удалить</Btn>
            <Btn sm onClick={() => go("export")}>Экспортировать выбранные</Btn>
          </div>
        </div>
        <div style={{ overflowX: "auto" }}>
          <table className="tbl">
            <thead>
              <tr>
                <th><Check on={allVisibleSelected} label="Выбрать все строки" onClick={() => setSelectedIds(allVisibleSelected ? [] : visibleRows.map((row) => row.id))} /></th>
                <th>Текст</th><th>Метка</th><th>Источник</th><th>Тип</th><th>Статус</th><th>Версия промпта</th><th></th>
              </tr>
            </thead>
            <tbody>
              {visibleRows.map((r) => (
                <tr key={r.id} className={r.kind === "synth" ? "synth" : ""}>
                  <td><Check on={selectedIds.includes(r.id)} label={`Выбрать ${r.id}`} onClick={() => toggleSelected(r.id)} /></td>
                  <td className="txt" title={r.text}>{r.text}</td>
                  <td><span className="row center" style={{ gap: 6 }}><SentDot s={r.label} />{r.label}</span></td>
                  <td className="faint">{r.source}</td>
                  <td>{r.kind === "synth" ? <Tag kind="synth">синт.</Tag> : <Tag kind="real">реальн.</Tag>}</td>
                  <td>{r.verified ? <span className="faint">✓ проверен</span> : <span style={{color:"var(--neg)"}}>● не проверен</span>}</td>
                  <td className="faint">{r.promptVersion || <span title="реальные данные — без версии">—</span>}</td>
                  <td><Btn sm variant="ghost" onClick={() => openRow(r.id)}>›</Btn></td>
                </tr>
              ))}
              {!visibleRows.length && <tr><td colSpan="8" className="empty-state">По выбранным фильтрам ничего не найдено</td></tr>}
            </tbody>
          </table>
        </div>
        <div className="row between center" style={{ marginTop: 12 }}>
          <span className="faint">Показано {visibleRows.length} из {dataset.length} · синтетические выделены цветом</span>
          <Btn sm variant="ghost" onClick={() => { setQuery(""); setLabel("all"); setKind("all"); setStatus("all"); clearFilter(); }}>Сбросить фильтры</Btn>
        </div>
      </Box>
    </div>
  );
}

/* ===== Окно 4. Карточка ручной разметки ===== */
function ScreenAnnotate({ go }) {
  const { dataset, activeId, setActiveId, updateRecord, removeRecords, flash } = useDemo();
  const record = dataset.find((item) => item.id === activeId) || dataset[0];
  const [draft, setDraft] = React.useState(record || {});

  React.useEffect(() => {
    if (record) setDraft(record);
  }, [record && record.id]);

  if (!record) {
    return (
      <div className="screen">
        <ScreenHead crumb="ПРОЕКТ · РУЧНАЯ РАЗМЕТКА" title="Ручная разметка" sub="Для разметки нужны импортированные примеры." />
        <EmptyDatasetState go={go} />
      </div>
    );
  }

  const index = dataset.findIndex((item) => item.id === record.id);
  const save = (next) => {
    updateRecord(record.id, { ...draft, verified: true });
    flash("Изменения сохранены");
    if (next) {
      const nextRecord = dataset[(index + 1) % dataset.length];
      setActiveId(nextRecord.id);
    }
  };
  const remove = () => {
    const nextRecord = dataset[index + 1] || dataset[index - 1];
    removeRecords([record.id]);
    if (nextRecord) setActiveId(nextRecord.id);
    flash("Пример удалён");
    go("table");
  };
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
          <span className="annot">Очередь разметки · {index + 1} из {dataset.length}</span>
          <div className="fill" style={{ maxWidth: 420 }}><div className="prog"><div style={{ width: `${((index + 1) / dataset.length) * 100}%` }}></div></div></div>
          <span className="faint">{Math.round(((index + 1) / dataset.length) * 100)}%</span>
        </div>
      </Box>

      <div className="sidebar-2">
        <div className="col">
          <Box label="Текст примера">
            <textarea className="field text-editor" value={draft.text || ""} onChange={(event) => setDraft({ ...draft, text: event.target.value })} />
          </Box>

          <Box label="Метка тональности" hint={`текущая: ${record.label}`}>
            <div className="row wrap">
              {["positive", "negative", "neutral"].map((item) => (
                <Chip key={item} tone={item.slice(0, 3)} active={draft.label === item} onClick={() => setDraft({ ...draft, label: item })}>
                  {draft.label === item ? "● " : ""}{item}
                </Chip>
              ))}
            </div>
          </Box>

          <div className="cols-2">
            <Box label="Объект оценки">
              <input className="field" value={draft.target || ""} onChange={(event) => setDraft({ ...draft, target: event.target.value })} />
            </Box>
            <Box label="Тип объекта">
              <div className="row wrap">
                {["человек", "организация", "событие", "продукт", "сервис", "другое"].map((item) => (
                  <Chip key={item} active={draft.targetType === item} onClick={() => setDraft({ ...draft, targetType: item })}>{item}</Chip>
                ))}
              </div>
            </Box>
          </div>

          <Box label="Комментарий разметчика">
            <textarea className="field" rows="3" value={draft.comment || ""} onChange={(event) => setDraft({ ...draft, comment: event.target.value })} placeholder="Комментарий к решению…" />
          </Box>

          <div className="row between center">
            <Btn variant="danger" onClick={remove}>Удалить</Btn>
            <div className="row">
              <Btn variant="ghost" onClick={() => setActiveId(dataset[(index + 1) % dataset.length].id)}>Пропустить</Btn>
              <Btn onClick={() => save(false)}>Сохранить</Btn>
              <Btn variant="primary" onClick={() => save(true)}>Сохранить и следующий →</Btn>
            </div>
          </div>
        </div>

        <Box label="Метаданные">
          <table className="tbl">
            <tbody>
              <tr><td className="faint">Источник</td><td>{record.source}</td></tr>
              <tr><td className="faint">Происхождение</td><td><Tag kind={record.kind}>{record.kind === "real" ? "реальный" : "синтетический"}</Tag></td></tr>
              <tr><td className="faint">Версия промпта</td><td>{record.promptVersion || "—"}</td></tr>
              <tr><td className="faint">Статус</td><td><span style={{color: record.verified ? "var(--pos)" : "var(--neg)"}}>{record.verified ? "проверен" : "не проверен"}</span></td></tr>
              <tr><td className="faint">ID</td><td className="faint">{record.id}</td></tr>
            </tbody>
          </table>
          <Btn sm variant="ghost" style={{ marginTop: 10 }}>⊘ История изменений →</Btn>
        </Box>
      </div>
    </div>
  );
}

Object.assign(window, { ScreenOverview, ScreenImport, ScreenTable, ScreenAnnotate });
