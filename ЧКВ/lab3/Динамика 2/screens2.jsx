/* screens2.jsx — Окна 5-7 */

/* ===== Окно 5. Настройка параметров генерации ===== */
function CountField({ cls, dot, label }) {
  const store = useStore();
  const v = store.state.params.counts[cls];
  return (
    <div className="barrow">
      <span className="row center" style={{ gap: 6 }}><span className={`dot ${dot}`}></span>{label}</span>
      <div className="row center" style={{ gap: 6, justifyContent: "flex-end" }}>
        <input value={v} onChange={(e) => store.setCount(cls, parseInt(e.target.value.replace(/\D/g, "")) || 0)}
          style={{ width: 64, textAlign: "center", border: "1px solid var(--line)", borderRadius: 6, padding: "6px 4px", fontFamily: "inherit", fontSize: 14, background: "var(--paper)", color: "var(--ink)" }} />
      </div>
      <span className="faint" style={{ fontSize: 11.5 }}>шт.</span>
    </div>
  );
}

/* группа чипов с возможностью добавить свой вариант */
function AddableChips({ base, extra, selected, multi, onToggle, onAdd, placeholder }) {
  const [adding, setAdding] = React.useState(false);
  const [val, setVal] = React.useState("");
  const opts = [...base, ...(extra || []).filter((e) => !base.includes(e))];
  const isSel = (o) => (multi ? selected.includes(o) : selected === o);
  const commit = () => { if (val.trim()) onAdd(val.trim()); setVal(""); setAdding(false); };
  return (
    <div className="row wrap">
      {opts.map((o) => (
        <Chip key={o} active={isSel(o)} onClick={() => onToggle(o)}>{isSel(o) ? "✓ " : ""}{o}</Chip>
      ))}
      {adding ? (
        <input autoFocus value={val} placeholder={placeholder || "свой вариант"}
          onChange={(e) => setVal(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") commit(); if (e.key === "Escape") { setAdding(false); setVal(""); } }}
          onBlur={commit}
          style={{ border: "1.5px solid var(--accent)", borderRadius: 999, padding: "5px 12px", fontFamily: "inherit", fontSize: 13, background: "var(--paper)", color: "var(--ink)", width: 150 }} />
      ) : (
        <Chip onClick={() => setAdding(true)}>＋ добавить</Chip>
      )}
    </div>
  );
}

function ScreenGenerate({ go }) {
  const store = useStore();
  const p = store.state.params;
  const imported = store.state.imported;
  const total = p.counts.positive + p.counts.negative + p.counts.neutral;
  const [newCustom, setNewCustom] = React.useState("");
  const [adding, setAdding] = React.useState(false);
  const [paramsImported, setParamsImported] = React.useState(false);
  const [savedVersion, setSavedVersion] = React.useState(null);

  const addCustom = () => { store.addCustom(newCustom); setNewCustom(""); setAdding(false); };
  const fsNote = { no: "few-shot выключен", prep: "подготовленные примеры", proj: `few-shot: примеры из проекта` }[p.fewshot];
  const importParams = () => { store.importParams(); setParamsImported(true); setSavedVersion(null); };
  const savePrompt = () => { const version = store.savePrompt(); setSavedVersion(version); };

  if (!imported) {
    return (
      <div className="screen">
        <ScreenHead
          crumb="ПРОЕКТ · НАСТРОЙКА ГЕНЕРАЦИИ"
          title="Параметры генерации"
          sub="Генерация станет доступна после создания набора данных."
          actions={<Btn onClick={() => go("overview")}>← К проекту</Btn>}
        />
        <NotImported go={go} />
      </div>
    );
  }

  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · НАСТРОЙКА ГЕНЕРАЦИИ"
        title="Параметры генерации"
        sub="Соберите набор параметров — система сама сформирует промпты, без ручного написания каждого запроса."
        actions={<><Btn onClick={() => go("overview")}>← К проекту</Btn><Btn variant="primary" onClick={importParams}>↥ Импортировать набор параметров</Btn></>}
      />

      {paramsImported && (
        <div className="filter-banner" style={{ borderColor: "var(--pos)", background: "var(--pos-soft)" }}>
          <span className="ic" style={{ color: "var(--pos)", fontWeight: 700 }}>✓</span>
          <div>Набор <b>support_reviews_params.json</b> импортирован в текущий проект.</div>
          <button className="reset" onClick={() => setParamsImported(false)}>Скрыть</button>
        </div>
      )}

      <Box flat tint style={{ marginBottom: "var(--gap)" }}>
        <div className="row between wrap center">
          <div style={{ minWidth: 320, flex: 1 }}>
            <label className="field-label">Название промпта</label>
            <input className="field" value={p.name} placeholder={`Будет присвоено автоматически: Промпт ${String((store.state.promptVersions || []).length + 1).padStart(3, "0")}`}
              onChange={(e) => { store.setParams({ name: e.target.value }); setSavedVersion(null); }} />
          </div>
          <div className="faint" style={{ fontSize: 12, maxWidth: 270 }}>
            Название можно не указывать. При сохранении система создаст имя и новую версию автоматически.
          </div>
        </div>
        <Hint>Параметры ниже описывают, <b>что</b> и <b>сколько</b> сгенерировать. Система собирает из них промпт автоматически — менять можно любой блок, предпросмотр промпта справа обновляется на лету.</Hint>
      </Box>

      <div className="sidebar-2">
        <div className="col">
          <Box label="Классы и количество">
            <div className="barset">
              <CountField cls="positive" dot="pos" label="positive" />
              <CountField cls="negative" dot="neg" label="negative" />
              <CountField cls="neutral" dot="neu" label="neutral" />
            </div>
            <p className="faint" style={{ fontSize: 12, marginBottom: 0, marginTop: 10 }}>Итого к генерации: <b style={{ color: "var(--ink)" }}>{total}</b> примеров</p>
            <Hint>Число примеров каждого класса. Значения задаются вписыванием.</Hint>
          </Box>

          <div className="cols-2">
            <Box label="Стиль текста">
              <AddableChips base={STYLE_OPTS} extra={p.extraStyles} selected={p.styles} multi
                onToggle={(s) => store.toggleArr("styles", s)}
                onAdd={(s) => store.addOption("extraStyles", "styles", s, true)}
                placeholder="свой стиль" />
              <Hint>Формат и длина текста примера. Можно выбрать несколько или добавить свой.</Hint>
            </Box>
            <Box label="Уровень формальности">
              <Seg options={[{ v: "i", l: "Разгов." }, { v: "n", l: "Нейтр." }, { v: "f", l: "Офиц." }]} value={p.formality} onChange={(v) => store.setParams({ formality: v })} />
              <Hint>Тон высказывания — от разговорного до официально-делового.</Hint>
            </Box>
          </div>

          <div className="cols-2">
            <Box label="Темы и подтемы">
              <AddableChips base={THEME_OPTS} extra={p.extraThemes} selected={p.themes} multi
                onToggle={(th) => store.toggleArr("themes", th)}
                onAdd={(th) => store.addOption("extraThemes", "themes", th, true)}
                placeholder="своя тема" />
              <Hint>Предметные области, о чём примеры. Влияют на отбор few-shot примеров.</Hint>
            </Box>
            <Box label="Контекст">
              <AddableChips base={CONTEXT_OPTS} extra={p.extraContexts} selected={p.context}
                onToggle={(c) => store.setParams({ context: c })}
                onAdd={(c) => store.addOption("extraContexts", "context", c, false)}
                placeholder="свой контекст" />
              <Hint>Масштаб ситуации, упоминаемой в тексте.</Hint>
            </Box>
          </div>

          <Box label="Использование примеров из датасета">
            <Seg options={[{ v: "no", l: "Без примеров" }, { v: "prep", l: "Подготовленные" }, { v: "proj", l: "Из проекта" }]} value={p.fewshot} onChange={(v) => store.setParams({ fewshot: v })} />
            <p className="faint" style={{ fontSize: 12, marginBottom: 0, marginTop: 10 }}>{fsNote}</p>
            <Hint>few-shot — подсказка модели готовыми примерами из датасета.</Hint>
          </Box>

          <Box label="Свои параметры промпта">
            <div className="row wrap center" style={{ gap: 8 }}>
              {p.custom.length === 0 && <span className="faint" style={{ fontSize: 12.5 }}>Параметров пока нет</span>}
              {p.custom.map((c) => (
                <span key={c} className="tag" style={{ cursor: "pointer" }} onClick={() => store.removeCustom(c)}>{c} ✕</span>
              ))}
            </div>
            {adding ? (
              <div className="row center" style={{ gap: 8, marginTop: 12 }}>
                <input className="field fill" autoFocus value={newCustom} placeholder="напр. избегать канцелярита"
                  onChange={(e) => setNewCustom(e.target.value)} onKeyDown={(e) => e.key === "Enter" && addCustom()} />
                <Btn sm variant="primary" onClick={addCustom}>Добавить</Btn>
                <Btn sm variant="ghost" onClick={() => { setAdding(false); setNewCustom(""); }}>Отмена</Btn>
              </div>
            ) : (
              <Btn sm variant="ghost" style={{ marginTop: 12 }} onClick={() => setAdding(true)}>＋ Добавить параметр промпта</Btn>
            )}
            <Hint>Произвольные параметры, добавляемые к шаблону промпта помимо готовых блоков. Нажмите на тег, чтобы удалить.</Hint>
          </Box>
        </div>

        <div className="col">
          <Box label="Промпт" hint={p.manual ? "ручной режим" : "сборка из параметров"}>
            <div className="row between center" style={{ marginBottom: 10 }}>
              <Seg options={[{ v: "auto", l: "Из параметров" }, { v: "manual", l: "Вручную" }]} value={p.manual ? "manual" : "auto"}
                onChange={(v) => store.setParams({ manual: v === "manual", manualText: v === "manual" && p.manualText == null ? promptPreview() : p.manualText })} />
            </div>
            {p.manual ? (
              <>
                <textarea className="field" value={p.manualText != null ? p.manualText : promptPreview()}
                  onChange={(e) => store.setParams({ manualText: e.target.value })}
                  style={{ minHeight: 240, fontFamily: "ui-monospace, Menlo, monospace", fontSize: 13, lineHeight: 1.6, resize: "vertical", whiteSpace: "pre-wrap" }} />
                <p className="faint" style={{ fontSize: 11.5, marginBottom: 0, marginTop: 8 }}>
                  Ручные правки сохранятся как новая версия промпта. Переменные в фигурных скобках, напр. {"{count}"}, подставляются при запуске.
                </p>
              </>
            ) : (
              <Placeholder style={{ minHeight: 240, alignItems: "flex-start", justifyContent: "flex-start", textAlign: "left", lineHeight: 1.6, whiteSpace: "pre-wrap", fontFamily: "ui-monospace, Menlo, monospace", fontSize: 12.5, color: "var(--ink)" }}>
                {promptPreview()}
              </Placeholder>
            )}
          </Box>
          {(savedVersion || store.state.activePromptVersion) && (
            <Box label="Текущая версия" flat tint>
              {(() => {
                const v = savedVersion || store.state.activePromptVersion;
                return <div className="row between center"><b>{v.name}</b><Tag>{v.revision}</Tag></div>;
              })()}
            </Box>
          )}
          <div className="col" style={{ gap: 10 }}>
            <Btn variant="primary" onClick={() => { store.startGeneration(); go("review"); }} disabled={total === 0 || !!store.state.generating}>⚡ Сгенерировать примеры ({total})</Btn>
            <Btn onClick={savePrompt}>Сохранить новую версию промпта</Btn>
            <Btn variant="ghost" onClick={() => { store.setParams({ ...PARAMS_DEFAULT }); }}>↺ Сбросить к значениям по умолчанию</Btn>
            <Btn variant="ghost" onClick={() => go("overview")}>Отмена</Btn>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ===== Окно 6. Просмотр и проверка сгенерированных примеров ===== */
const STATUS_MAP = {
  accepted: { l: "принят · проверен", c: "var(--pos)" },
  rejected: { l: "отклонён", c: "var(--neg)" },
  check: { l: "требует проверки", c: "oklch(0.6 0.12 75)" },
  committed: { l: "добавлен в датасет", c: "var(--accent)" },
};
function ReviewText({ text, object }) {
  const value = object === "—" ? "" : object;
  if (!value) return <>«{text}»</>;
  const escaped = value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return (
    <>
      «{text.split(new RegExp(`(${escaped})`, "i")).map((part, i) =>
        part.toLowerCase() === value.toLowerCase()
          ? <span key={i} className="tok">{part}</span>
          : <React.Fragment key={i}>{part}</React.Fragment>
      )}»
    </>
  );
}
function ScreenReview({ go }) {
  const store = useStore();
  const imported = store.state.imported;
  const openProblem = (label) => { window.__problemFilter = label; go("table"); };
  const gs = genStats();
  const all = store.state.generated || [];
  const max = Math.max(1, gs.total);

  const [fcls, setFcls] = React.useState("all");
  const [fst, setFst] = React.useState("all");
  const [editId, setEditId] = React.useState(null);
  const rows = all.filter((r) => (fcls === "all" || r.s === fcls) && (fst === "all" || r.status === fst));

  const [committed, setCommitted] = React.useState(0);
  const doCommit = () => { const n = store.commitAccepted(); setCommitted(n); };
  const gen = store.state.generating; // партия «приходит» по одному примеру

  if (!imported) {
    return (
      <div className="screen">
        <ScreenHead
          crumb="ПРОЕКТ · ПРОВЕРКА СИНТЕТИЧЕСКИХ ПРИМЕРОВ"
          title="Сгенерированные примеры"
          sub="Проверка станет доступна после создания набора данных."
        />
        <NotImported go={go} />
      </div>
    );
  }

  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · ПРОВЕРКА СИНТЕТИЧЕСКИХ ПРИМЕРОВ"
        title="Сгенерированные примеры"
        sub="Просмотрите результаты и примите только качественные строки — без автодобавления в датасет."
        actions={<><Btn onClick={() => go("generate")}>← К настройкам</Btn>{gs.has && <Btn variant="primary" onClick={doCommit} disabled={!gs.accepted || !!gen}>＋ Добавить принятые ({gs.accepted}) в датасет</Btn>}</>}
      />

      {!gs.has ? (
        <Box flat tint>
          <div className="col center" style={{ gap: 14, padding: "40px 0", textAlign: "center" }}>
            <div style={{ fontSize: 17, fontWeight: 600 }}>Примеры ещё не сгенерированы</div>
            <p className="faint" style={{ maxWidth: 420, margin: 0 }}>Задайте параметры на экране настройки и запустите генерацию — партия примеров появится здесь для проверки.</p>
            <Btn variant="primary" onClick={() => store.startGeneration()}>⚡ Сгенерировать партию</Btn>
            <Btn variant="ghost" onClick={() => go("generate")}>Открыть настройки генерации</Btn>
          </div>
        </Box>
      ) : (
        <>
          {gen && (
            <div className="filter-banner">
              <span className="ic spin" style={{ color: "var(--accent)", fontWeight: 700 }}>◌</span>
              <div>Генерация примеров… <b>{gen.done} из {gen.total}</b> · модель подставляет тексты из заготовок</div>
              <div className="fill" style={{ maxWidth: 220 }}>
                <div className="prog"><div style={{ width: Math.round((gen.done / gen.total) * 100) + "%", transition: "width .15s" }}></div></div>
              </div>
            </div>
          )}
          {committed > 0 && (
            <div className="filter-banner" style={{ borderColor: "var(--pos)", background: "var(--pos-soft)" }}>
              <span className="ic" style={{ color: "var(--pos)", fontWeight: 700 }}>✓</span>
              <div>Добавлено <b>{fmt(committed)}</b> принятых примеров в датасет.</div>
              <button className="reset" onClick={() => go("table")}>Открыть датасет →</button>
            </div>
          )}

          {/* статистика */}
          <div className="cols-4" style={{ marginBottom: "var(--gap)" }}>
            <Box flat tint><Stat num={fmt(gs.total)} label="сгенерировано" /></Box>
            <Box flat tint><Stat num={fmt(gs.accepted + gs.committed)} label="принято" /></Box>
            <Box flat tint><Stat num={fmt(gs.rejected)} label="отклонено" /></Box>
            <Box flat tint><Stat num={fmt(gs.check)} label="требует проверки" /></Box>
          </div>

          <Box flat tint style={{ marginBottom: "var(--gap)" }}>
            <div className="row between wrap center">
              <div className="row wrap center">
                <span className="field-label" style={{ margin: 0 }}>Фильтры:</span>
                <SelField value={fcls} onChange={setFcls} options={[["all", "Класс: все"], ["positive", "positive"], ["negative", "negative"], ["neutral", "neutral"]]} style={{ minWidth: 130 }} />
                <SelField value={fst} onChange={setFst} options={[["all", "Статус: все"], ["check", "требует проверки"], ["accepted", "принятые"], ["rejected", "отклонённые"], ["committed", "добавленные"]]} style={{ minWidth: 160 }} />
              </div>
              <div className="row wrap center">
                <Btn sm disabled={!!gen} onClick={() => store.acceptAll()}>✓ Принять все</Btn>
                <Btn sm variant="ghost" disabled={!!gen} onClick={() => { store.startGeneration(); setCommitted(0); }}>↻ Перегенерировать</Btn>
              </div>
            </div>
          </Box>

          <div className="sidebar-2">
            <Box flat>
              <div className="col" style={{ gap: 12 }}>
                {rows.length === 0 && !gen && <p className="faint" style={{ textAlign: "center", padding: "20px 0" }}>Под фильтр ничего не подходит</p>}
                {gen && (
                  <Placeholder style={{ minHeight: 56 }}>
                    <span><span className="spin" style={{ marginRight: 8 }}>◌</span>генерируется пример {gen.done + 1} из {gen.total}…</span>
                  </Placeholder>
                )}
                {rows.map((r) => {
                  const committedRow = r.status === "committed";
                  const editing = editId === r.id;
                  return (
                  <div key={r.id} className={`box flat tint ${gen ? "gen-arrive" : ""}`} style={{ padding: 14, opacity: r.status === "rejected" && !editing ? 0.55 : 1 }}>
                    {editing ? (
                      <div className="col" style={{ gap: 10 }}>
                        <div>
                          <label className="field-label">Текст примера</label>
                          <textarea className="field" value={r.t} onChange={(e) => store.updateGen(r.id, { t: e.target.value })}
                            style={{ minHeight: 70, resize: "vertical", fontFamily: "inherit", fontSize: 15, lineHeight: 1.45, width: "100%" }} autoFocus />
                        </div>
                        <div className="cols-2">
                          <div>
                            <label className="field-label">Тональность</label>
                            <div className="row wrap">
                              <Chip tone="pos" active={r.s === "positive"} onClick={() => store.updateGen(r.id, { s: "positive" })}>positive</Chip>
                              <Chip tone="neg" active={r.s === "negative"} onClick={() => store.updateGen(r.id, { s: "negative" })}>negative</Chip>
                              <Chip tone="neu" active={r.s === "neutral"} onClick={() => store.updateGen(r.id, { s: "neutral" })}>neutral</Chip>
                            </div>
                          </div>
                          <div>
                            <label className="field-label">Объект оценки · выберите в тексте</label>
                            <div className="row wrap" style={{ gap: 6 }}>
                              {sentenceTokens(r.t).map((token) => {
                                const selected = r.th !== "—" && r.th.toLowerCase() === token.toLowerCase();
                                return (
                                  <Chip key={token} active={selected}
                                    onClick={() => store.updateGen(r.id, { th: selected ? "—" : token.toLowerCase() })}>
                                    {selected ? "✓ " : ""}{token}
                                  </Chip>
                                );
                              })}
                            </div>
                          </div>
                        </div>
                        <div className="row" style={{ justifyContent: "flex-end" }}>
                          <Btn sm variant="primary" onClick={() => setEditId(null)}>Готово</Btn>
                        </div>
                      </div>
                    ) : (
                    <div className="row between" style={{ alignItems: "flex-start", gap: 14 }}>
                      <div className="fill">
                        <div style={{ fontSize: 15.5, lineHeight: 1.45, marginBottom: 8 }}><ReviewText text={r.t} object={r.th} /></div>
                        <div className="row wrap center" style={{ gap: 7 }}>
                          <span className="chip" style={{ gap: 6 }}><SentDot s={r.s} />{r.s}</span>
                          <span className="tag">объект: {r.th}</span>
                          <span style={{ color: STATUS_MAP[r.status].c, fontSize: 12, fontWeight: 600 }}>● {STATUS_MAP[r.status].l}</span>
                          {r.reviewed && <span className="tag" style={{ borderColor: "var(--pos)", color: "var(--pos)" }}>✓ проверен</span>}
                        </div>
                      </div>
                      <div className="col" style={{ gap: 6, width: 120, flexShrink: 0 }}>
                        {committedRow ? (
                          <span className="faint" style={{ fontSize: 12, textAlign: "center", padding: "8px 0" }}>в датасете</span>
                        ) : (
                          <>
                            <Btn sm variant={r.status === "accepted" ? "primary" : ""} onClick={() => store.setStatus(r.id, "accepted")}>{r.status === "accepted" ? "✓ Принят" : "✓ Принять"}</Btn>
                            <Btn sm variant={r.status === "rejected" ? "danger" : "ghost"} onClick={() => store.setStatus(r.id, "rejected")}>{r.status === "rejected" ? "✕ Отклонён" : "✕ Отклонить"}</Btn>
                            <Btn sm variant="ghost" onClick={() => setEditId(r.id)}>✎ Редактировать</Btn>
                          </>
                        )}
                      </div>
                    </div>
                    )}
                  </div>
                  );
                })}
              </div>
            </Box>

            <div className="col">
              <Box label="Распределение текущей партии" hint="сгенерированные примеры">
                <div className="barset">
                  <Bar label="Positive" value={gs.cls.positive} max={max} tone="pos" count={fmt(gs.cls.positive)} />
                  <Bar label="Negative" value={gs.cls.negative} max={max} tone="neg" count={fmt(gs.cls.negative)} />
                  <Bar label="Neutral" value={gs.cls.neutral} max={max} tone="neu" count={fmt(gs.cls.neutral)} />
                </div>
              </Box>
              {gs.short > 0 && (
                <Box label="Предупреждения">
                  <div className="col" style={{ gap: 9 }}>
                    <Alert warn onClick={() => setFst("check")} cta="Отфильтровать →">{gs.short} текст(ов) короче 3 слов</Alert>
                  </div>
                </Box>
              )}
              <Btn variant="primary" onClick={doCommit} disabled={!gs.accepted || !!gen}>＋ Добавить принятые ({gs.accepted}) в датасет</Btn>
              <Btn onClick={() => go("export")}>→ К панели качества</Btn>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

/* ===== Окно 7. Проверка качества и экспорт ===== */
function computeMetrics(rows) {
  const texts = rows.map((r) => r.t);
  const allWords = texts.join(" ").toLowerCase().match(/[\wа-яё]+/giu) || [];
  const uniq = new Set(allWords);
  const ttr = allWords.length ? uniq.size / allWords.length : 0;
  // биграммы
  const bigrams = [];
  texts.forEach((t) => {
    const w = (t.toLowerCase().match(/[\wа-яё]+/giu) || []);
    for (let i = 0; i < w.length - 1; i++) bigrams.push(w[i] + " " + w[i + 1]);
  });
  const distinct2 = bigrams.length ? new Set(bigrams).size / bigrams.length : 0;
  const dups = rows.filter((r) => r.dup).length;
  const avgLen = rows.length ? allWords.length / rows.length : 0;
  // грубая оценка близости: 1 - distinct2
  const cosine = bigrams.length ? Math.max(0, 1 - distinct2) * 0.5 : 0;
  return { ttr, distinct2, dups, avgLen, cosine, selfBleu: Math.max(0, 1 - distinct2) * 0.4 };
}

function downloadDataset(rows, exp) {
  const meta = exp.meta;
  const recs = rows.map((r) => {
    const o = { text: r.t, sentiment: r.s, object: r.obj, object_type: r.ot, source: r.kind };
    if (meta.prompt) o.prompt_version = r.v;
    if (meta.status) o.reviewed = r.reviewed;
    if (meta.history && r.comment) o.comment = r.comment;
    return o;
  });
  let content = "", mime = "text/plain", ext = exp.format;
  if (exp.format === "json") { content = JSON.stringify(recs, null, 2); mime = "application/json"; }
  else if (exp.format === "jsonl") { content = recs.map((r) => JSON.stringify(r)).join("\n"); mime = "application/x-jsonlines"; }
  else {
    const cols = Object.keys(recs[0] || { text: "", sentiment: "" });
    const esc = (v) => `"${String(v == null ? "" : v).replace(/"/g, '""')}"`;
    content = [cols.join(","), ...recs.map((r) => cols.map((c) => esc(r[c])).join(","))].join("\n");
    mime = "text/csv";
  }
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = `tonlab_dataset.${ext}`;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function ScreenExport({ go }) {
  const store = useStore();
  const imported = store.state.imported;
  const tot = datasetTotals();
  const exp = store.state.exp;
  const openProblem = (label) => { window.__problemFilter = label; go("table"); };
  const [done, setDone] = React.useState(false);

  if (!imported) {
    return (
      <div className="screen">
        <ScreenHead crumb="ПРОЕКТ · КАЧЕСТВО И ЭКСПОРТ" title="Качество и экспорт датасета" sub="Оцените итоговый состав и сохраните набор." />
        <NotImported go={go} />
      </div>
    );
  }

  const plan = exportPlan();
  const m = computeMetrics(store.state.rows);
  const planM = computeMetrics(plan);
  const planTot = (() => {
    const cls = { positive: 0, negative: 0, neutral: 0 };
    let real = 0, synth = 0;
    plan.forEach((r) => { if (cls[r.s] != null) cls[r.s]++; r.kind === "synth" ? synth++ : real++; });
    return { total: plan.length, cls, real, synth };
  })();

  const negTarget = 33;
  const negShare = tot.total ? Math.round((tot.cls.negative / tot.total) * 100) : 0;

  const doDownload = () => {
    if (!plan.length) return;
    downloadDataset(plan, exp);
    setDone(true);
    store.notify(`Файл tonlab_dataset.${exp.format} скачан · ${fmt(plan.length)} строк`);
  };

  const CompRow = ({ val, label }) => (
    <div className="row center click" style={{ gap: 8, cursor: "pointer" }} onClick={() => store.setExport({ composition: val })}>
      <Check on={exp.composition === val} />{label}
    </div>
  );

  return (
    <div className="screen">
      <ScreenHead
        crumb="ПРОЕКТ · КАЧЕСТВО И ЭКСПОРТ"
        title="Качество и экспорт датасета"
        sub="Оцените итоговый состав и сохраните набор вместе с данными для воспроизводимости."
        actions={<Btn onClick={() => go("table")}>← К датасету</Btn>}
      />

      <div className="cols-4" style={{ marginBottom: "var(--gap)" }}>
        <Box><Stat num={fmt(tot.total)} label="итого примеров" /></Box>
        <Box><Stat num={m.ttr.toFixed(2)} label="TTR · доля уникальных слов" /></Box>
        <Box><Stat num={m.cosine.toFixed(2)} label="cosine · косинусная близость" /></Box>
        <Box><Stat num={fmt(m.dups)} label="повторов найдено" /></Box>
      </div>

      <div className="sidebar-2">
        <div className="col">
          <div className="cols-2">
            <Box label="Распределение по классам">
              <div className="barset">
                <Bar label="Positive" value={tot.cls.positive} max={tot.total || 1} tone="pos" count={fmt(tot.cls.positive)} />
                <Bar label="Negative" value={tot.cls.negative} max={tot.total || 1} tone="neg" count={fmt(tot.cls.negative)} />
                <Bar label="Neutral" value={tot.cls.neutral} max={tot.total || 1} tone="neu" count={fmt(tot.cls.neutral)} />
              </div>
            </Box>
            <Box label="Происхождение данных">
              <div className="barset">
                <Bar label="Реальные" value={tot.real} max={tot.total || 1} tone="accent" count={fmt(tot.real)} />
                <Bar label="Синтетика" value={tot.synth} max={tot.total || 1} tone="accent" count={fmt(tot.synth)} />
              </div>
            </Box>
          </div>

          <Box label="Разнообразие текста" hint="выше TTR и ниже близость — разнообразнее">
            <table className="tbl">
              <tbody>
                <tr><td>TTR — доля уникальных слов</td><td><b>{m.ttr.toFixed(2)}</b> <span className="faint">· {m.ttr > 0.6 ? "высокое" : "среднее"}</span></td></tr>
                <tr><td>Cosine similarity — косинусная близость (средняя)</td><td><b>{m.cosine.toFixed(2)}</b> <span className="faint">· {m.cosine < 0.4 ? "низкая, хорошо" : "повышенная"}</span></td></tr>
                <tr><td>Self-BLEU — самоповторяемость</td><td><b>{m.selfBleu.toFixed(2)}</b></td></tr>
                <tr><td>Distinct-2 — доля уникальных биграмм</td><td><b>{m.distinct2.toFixed(2)}</b></td></tr>
                <tr><td>Средняя длина текста</td><td><b>{m.avgLen.toFixed(1)}</b> слов</td></tr>
              </tbody>
            </table>
          </Box>

          <Box label="Предупреждения по итоговому набору" hint="нажмите, чтобы открыть строки">
            <div className="col" style={{ gap: 9 }}>
              {negShare < negTarget && <Alert warn onClick={() => openProblem("Класс negative")}>negative ниже целевой доли ({negShare}% против {negTarget}%)</Alert>}
              {m.dups > 0 && <Alert onClick={() => openProblem("Возможные повторы")}>{fmt(m.dups)} повтор(ов) — рекомендуется дедупликация перед экспортом</Alert>}
              {problems().missing.length > 0 && <Alert warn onClick={() => openProblem("Пропущенная метка")}>{problems().missing.length} строк без метки — не попадут в «только подтверждённые»</Alert>}
            </div>
          </Box>
        </div>

        <div className="col">
          <Box label="Состав экспорта">
            <div className="col" style={{ gap: 8 }}>
              <CompRow val="real" label="Только реальные" />
              <CompRow val="synth" label="Только синтетические" />
              <CompRow val="both" label="Реальные + синтетические" />
              <div className="head-rule" style={{ margin: "4px 0" }}></div>
              <div className="row center click" style={{ gap: 8, cursor: "pointer" }} onClick={() => store.setExport({ onlyConfirmed: !exp.onlyConfirmed })}>
                <Check on={exp.onlyConfirmed} />Только подтверждённые примеры
              </div>
            </div>
          </Box>

          <Box label="Формат экспорта">
            <Seg options={[{ v: "csv", l: "CSV" }, { v: "json", l: "JSON" }, { v: "jsonl", l: "JSONL" }]} value={exp.format} onChange={(v) => store.setExport({ format: v })} />
          </Box>

          <Box label="Сохранять метаданные">
            <div className="col" style={{ gap: 8 }}>
              <div className="row center click" style={{ gap: 8, cursor: "pointer" }} onClick={() => store.setExportMeta("prompt", !exp.meta.prompt)}><Check on={exp.meta.prompt} />Атрибуты промпта</div>
              <div className="row center click" style={{ gap: 8, cursor: "pointer" }} onClick={() => store.setExportMeta("history", !exp.meta.history)}><Check on={exp.meta.history} />История изменений</div>
              <div className="row center click" style={{ gap: 8, cursor: "pointer" }} onClick={() => store.setExportMeta("status", !exp.meta.status)}><Check on={exp.meta.status} />Статусы проверки</div>
            </div>
          </Box>

          <Box label="Что попадёт в экспорт" tint>
            <table className="tbl">
              <tbody>
                <tr><td className="faint">Будет экспортировано</td><td><b>{fmt(planTot.total)} строк</b></td></tr>
                <tr><td className="faint">Состав</td><td>{exp.composition === "real" ? "только реальные" : exp.composition === "synth" ? "только синтетические" : "реальные + синтетические"}{exp.onlyConfirmed ? " · только подтверждённые" : ""}</td></tr>
                <tr><td className="faint">Реальные / синт.</td><td>{fmt(planTot.real)} / {fmt(planTot.synth)}</td></tr>
                <tr><td className="faint">Формат</td><td>{exp.format.toUpperCase()}</td></tr>
                <tr><td className="faint">Метаданные</td><td>{[exp.meta.prompt && "промпт", exp.meta.history && "история", exp.meta.status && "статус"].filter(Boolean).join(", ") || "без метаданных"}</td></tr>
              </tbody>
            </table>
          </Box>

          {done && <div className="filter-banner" style={{ borderColor: "var(--pos)", background: "var(--pos-soft)" }}><span className="ic" style={{ color: "var(--pos)", fontWeight: 700 }}>✓</span><div>Файл <b>tonlab_dataset.{exp.format}</b> скачан · {fmt(planTot.total)} строк</div></div>}
          <Btn variant="primary" onClick={doDownload} disabled={planTot.total === 0}>⤓ Скачать датасет ({fmt(planTot.total)})</Btn>
          {planTot.total === 0 && <p className="faint" style={{ fontSize: 12, textAlign: "center", margin: 0 }}>Под выбранные условия ничего не подходит</p>}
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { ScreenGenerate, ScreenReview, ScreenExport, CountField, computeMetrics });
