/* shared.jsx — wireframe primitives, exported to window */
const { useState } = React;

function Box({ label, hint, tint, flat, children, style, className = "" }) {
  return (
    <div className={`box ${tint ? "tint" : ""} ${flat ? "flat" : ""} ${className}`} style={style}>
      {label && <div className="box-label">{label}{hint && <span className="hint">{hint}</span>}</div>}
      {children}
    </div>
  );
}

function Btn({ children, variant = "", sm, onClick, title, disabled, style }) {
  return (
    <button className={`btn ${variant} ${sm ? "sm" : ""}`} onClick={onClick} title={title} disabled={disabled} style={style}>
      {children}
    </button>
  );
}

function Field({ label, value, placeholder, type, style }) {
  return (
    <div style={style}>
      {label && <label className="field-label">{label}</label>}
      {type === "select" ? (
        <div className="field fake between"><span>{value || placeholder}</span><span>▾</span></div>
      ) : (
        <div className="field fake">{value || <span className="faint">{placeholder}</span>}</div>
      )}
    </div>
  );
}

function Chip({ children, tone = "", active, onClick }) {
  return (
    <span className={`chip ${tone} ${active ? "active" : ""}`} onClick={onClick} style={onClick ? { cursor: "pointer" } : null}>
      {children}
    </span>
  );
}

function Tag({ children, kind = "" }) {
  return <span className={`tag ${kind}`}>{children}</span>;
}

function Placeholder({ children, style }) {
  return <div className="ph" style={style}>{children}</div>;
}

function Stat({ num, label }) {
  return (
    <div className="stat">
      <div className="num">{num}</div>
      <div className="lbl">{label}</div>
    </div>
  );
}

function Bar({ label, value, max = 100, tone = "accent", count }) {
  const pct = Math.round((value / max) * 100);
  return (
    <div className="barrow">
      <span>{label}</span>
      <div className="bartrack"><div className={`barfill ${tone}`} style={{ width: pct + "%" }}></div></div>
      <span className="faint" style={{ textAlign: "right" }}>{count != null ? count : pct + "%"}</span>
    </div>
  );
}

function Alert({ children, warn }) {
  return (
    <div className={`alert ${warn ? "warn" : ""}`}>
      <span className="ic">{warn ? "▲" : "●"}</span>
      <div>{children}</div>
    </div>
  );
}

function Check({ on, onClick, label }) {
  return (
    <button
      type="button"
      className={`checkbox ${on ? "on" : ""}`}
      aria-pressed={Boolean(on)}
      aria-label={label}
      onClick={onClick}
    />
  );
}

function Seg({ options, value, onChange }) {
  return (
    <div className="seg">
      {options.map((o) => (
        <button key={o.v} className={value === o.v ? "on" : ""} onClick={() => onChange && onChange(o.v)}>{o.l}</button>
      ))}
    </div>
  );
}

function SentDot({ s }) {
  const m = { positive: "pos", negative: "neg", neutral: "neu" };
  return <span className={`dot ${m[s]}`}></span>;
}

function ScreenHead({ crumb, title, sub, actions }) {
  return (
    <>
      <div className="breadcrumb">{crumb}</div>
      <div className="screen-head">
        <div>
          <h1 className="screen-title">{title}</h1>
          {sub && <p className="screen-sub">{sub}</p>}
        </div>
        {actions && <div className="row" style={{ flexShrink: 0 }}>{actions}</div>}
      </div>
      <div className="head-rule"></div>
    </>
  );
}

function EmptyDatasetState({ go, text = "Сначала выполните демонстрационный импорт. После подтверждения здесь появится заготовленный набор." }) {
  return (
    <Box label="Датасет пока пуст" tint className="empty-dataset">
      <p className="lead">{text}</p>
      <Btn variant="primary" onClick={() => go("import")}>Перейти к импорту →</Btn>
    </Box>
  );
}

const DEMO_DATASET = [
  { id: "r-101", text: "Доставка пришла на день раньше, всё упаковано отлично.", label: "positive", target: "доставка", targetType: "сервис", source: "web", kind: "real", verified: true, promptVersion: null },
  { id: "r-102", text: "Приложение постоянно вылетает при оплате картой.", label: "negative", target: "приложение", targetType: "продукт", source: "app", kind: "real", verified: false, promptVersion: null },
  { id: "r-103", text: "Цена средняя, ничего особенного.", label: "neutral", target: "цена", targetType: "продукт", source: "web", kind: "real", verified: true, promptVersion: null },
  { id: "r-104", text: "Поддержка ответила за минуту и сразу оформила возврат.", label: "positive", target: "поддержка", targetType: "сервис", source: "app", kind: "real", verified: true, promptVersion: null },
  { id: "r-105", text: "Качество стало заметно хуже по сравнению с прошлым годом.", label: "negative", target: "качество", targetType: "продукт", source: "web", kind: "real", verified: false, promptVersion: null },
  { id: "r-106", text: "Заказ приняли, статус пока не изменился.", label: "neutral", target: "заказ", targetType: "сервис", source: "web", kind: "real", verified: false, promptVersion: null },
  { id: "s-201", text: "Нормальный продукт за свои деньги, без особого восторга.", label: "neutral", target: "продукт", targetType: "продукт", source: "demo-generator", kind: "synth", verified: true, promptVersion: "v2" },
  { id: "s-202", text: "После обновления оплата проходит быстро и без ошибок.", label: "positive", target: "оплата", targetType: "сервис", source: "demo-generator", kind: "synth", verified: false, promptVersion: "v3" },
  { id: "s-203", text: "Курьер снова опоздал и не предупредил о задержке.", label: "negative", target: "доставка", targetType: "сервис", source: "demo-generator", kind: "synth", verified: false, promptVersion: "v3" },
  { id: "s-204", text: "Интерфейс выглядит аккуратно, основные функции на месте.", label: "positive", target: "приложение", targetType: "продукт", source: "demo-generator", kind: "synth", verified: true, promptVersion: "v3" },
  { id: "s-205", text: "Условия тарифа не изменились.", label: "neutral", target: "тариф", targetType: "продукт", source: "demo-generator", kind: "synth", verified: false, promptVersion: "v3" },
  { id: "s-206", text: "Возврат занимает слишком много времени, сроки непонятны.", label: "negative", target: "возврат", targetType: "сервис", source: "demo-generator", kind: "synth", verified: false, promptVersion: "v3" },
];

const DEMO_GENERATED = [
  { id: "g-301", text: "Оплата картой второй день не проходит, приходится повторять заказ.", label: "negative", topic: "оплата", style: "короткое", promptVersion: "v3", status: "check" },
  { id: "g-302", text: "Поддержка ответила мгновенно и решила вопрос с возвратом.", label: "positive", topic: "поддержка", style: "отзыв", promptVersion: "v3", status: "accepted" },
  { id: "g-303", text: "Сервис.", label: "neutral", topic: "без темы", style: "короткое", promptVersion: "v3", status: "rejected" },
  { id: "g-304", text: "Доставка стала заметно быстрее после обновления логистики в регионе.", label: "positive", topic: "доставка", style: "новостной", promptVersion: "v3", status: "check" },
  { id: "g-305", text: "Комиссия при оплате оказалась выше указанной в условиях.", label: "negative", topic: "оплата", style: "отзыв", promptVersion: "v3", status: "accepted" },
  { id: "g-306", text: "Статус заказа обновился без дополнительных уведомлений.", label: "neutral", topic: "заказ", style: "новостной", promptVersion: "v3", status: "check" },
];

const GENERATED_TEMPLATES = {
  positive: [
    "Оплата прошла с первого раза, подтверждение пришло сразу.",
    "Поддержка быстро разобралась в ситуации и предложила удобное решение.",
    "Доставка приехала точно в выбранный интервал.",
  ],
  negative: [
    "Платёж снова отклонили без объяснения причины.",
    "Доставка задержалась, а новый срок так и не сообщили.",
    "После обновления приложение зависает при каждом запуске.",
  ],
  neutral: [
    "Заказ передан в службу доставки и ожидает назначения курьера.",
    "Тариф включает стандартный набор функций.",
    "Заявка зарегистрирована, срок ответа составляет два рабочих дня.",
  ],
};

const DemoContext = React.createContext(null);

function DemoProvider({ children }) {
  const [dataset, setDataset] = React.useState([]);
  const [generated, setGenerated] = React.useState([]);
  const [selectedIds, setSelectedIds] = React.useState([]);
  const [activeId, setActiveId] = React.useState(null);
  const [hasImported, setHasImported] = React.useState(false);
  const [notice, setNotice] = React.useState("");

  const flash = React.useCallback((message) => {
    setNotice(message);
    window.clearTimeout(window.__demoNoticeTimer);
    window.__demoNoticeTimer = window.setTimeout(() => setNotice(""), 2600);
  }, []);

  const updateRecord = React.useCallback((id, patch) => {
    setDataset((items) => items.map((item) => item.id === id ? { ...item, ...patch } : item));
  }, []);

  const importDemoDataset = React.useCallback(() => {
    setDataset(DEMO_DATASET.map((item) => ({ ...item })));
    setGenerated(DEMO_GENERATED.map((item) => ({ ...item })));
    setSelectedIds(["r-101", "r-102"]);
    setActiveId("r-102");
    setHasImported(true);
    flash(`Импортирован заготовленный набор: ${DEMO_DATASET.length} строк`);
  }, [flash]);

  const removeRecords = React.useCallback((ids) => {
    const remove = new Set(ids);
    setDataset((items) => items.filter((item) => !remove.has(item.id)));
    setSelectedIds((items) => items.filter((id) => !remove.has(id)));
  }, []);

  const toggleSelected = React.useCallback((id) => {
    setSelectedIds((items) => items.includes(id) ? items.filter((item) => item !== id) : [...items, id]);
  }, []);

  const addGenerated = React.useCallback((config) => {
    const labels = Object.entries(config.counts)
      .filter(([, count]) => Number(count) > 0)
      .map(([label]) => label);
    const selectedLabels = labels.length ? labels : ["negative"];
    const batch = Array.from({ length: 6 }, (_, index) => {
      const label = selectedLabels[index % selectedLabels.length];
      const templates = GENERATED_TEMPLATES[label];
      return {
        id: `g-${Date.now()}-${index}`,
        text: templates[index % templates.length],
        label,
        topic: config.topics[0] || "общая тема",
        style: config.styles[0] || "отзыв",
        promptVersion: config.manual ? "v4" : "v3",
        status: "check",
      };
    });
    setGenerated(batch);
    flash("Подставлены 6 заготовленных примеров по выбранным параметрам");
  }, [flash]);

  const addAcceptedToDataset = React.useCallback(() => {
    const accepted = generated.filter((item) => item.status === "accepted" && !item.added);
    if (!accepted.length) {
      flash("Нет новых принятых примеров");
      return 0;
    }
    setDataset((items) => [
      ...items,
      ...accepted.map((item) => ({
        id: `s-${item.id}`,
        text: item.text,
        label: item.label,
        target: item.topic,
        targetType: "сервис",
        source: "demo-generator",
        kind: "synth",
        verified: true,
        promptVersion: item.promptVersion,
      })),
    ]);
    setGenerated((items) => items.map((item) => item.status === "accepted" ? { ...item, added: true } : item));
    flash(`В датасет добавлено: ${accepted.length}`);
    return accepted.length;
  }, [generated, flash]);

  const value = {
    dataset,
    generated,
    selectedIds,
    activeId,
    hasImported,
    notice,
    setActiveId,
    setSelectedIds,
    setGenerated,
    updateRecord,
    removeRecords,
    toggleSelected,
    importDemoDataset,
    addGenerated,
    addAcceptedToDataset,
    flash,
  };

  return <DemoContext.Provider value={value}>{children}</DemoContext.Provider>;
}

function useDemo() {
  const value = React.useContext(DemoContext);
  if (!value) throw new Error("useDemo must be used inside DemoProvider");
  return value;
}

Object.assign(window, {
  Box, Btn, Field, Chip, Tag, Placeholder, Stat, Bar, Alert, Check, Seg, SentDot, ScreenHead,
  EmptyDatasetState, DemoProvider, useDemo,
});
