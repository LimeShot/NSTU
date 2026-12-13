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

function Chip({ children, tone = "", active, onClick, className = "" }) {
  return (
    <span className={`chip ${tone} ${active ? "active" : ""} ${className}`} onClick={onClick} style={onClick ? { cursor: "pointer" } : null}>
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

function Alert({ children, warn, onClick, cta = "Показать →" }) {
  return (
    <div className={`alert ${warn ? "warn" : ""} ${onClick ? "click" : ""}`} onClick={onClick}>
      <span className="ic">{warn ? "▲" : "●"}</span>
      <div>{children}</div>
      {onClick && <span className="go">{cta}</span>}
    </div>
  );
}

function Check({ on }) { return <span className={`checkbox ${on ? "on" : ""}`}></span>; }

function Hint({ children, label = "" }) {
  return (
    <details className="hint-d">
      <summary title="Подробнее">{label}</summary>
      <div className="hint-d-body">{children}</div>
    </details>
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

/* всплывающее уведомление стора (снизу по центру), опционально с действием */
function Toast() {
  const store = useStore();
  const t = store.state.toast;
  if (!t) return null;
  return (
    <div className="toast" key={t.id}>
      <span>{t.msg}</span>
      {t.action && <button className="toast-act" onClick={() => t.action.run()}>{t.action.label}</button>}
      <button className="toast-x" onClick={() => store.dismissToast()} title="Закрыть">✕</button>
    </div>
  );
}

/* кольцевая диаграмма распределения; data: [{ label, value, tone }] */
function Donut({ data }) {
  const R = 40, C = 2 * Math.PI * R;
  const colors = { pos: "var(--pos)", neg: "var(--neg)", neu: "var(--neu)", accent: "var(--accent)" };
  const tot = Math.max(1, data.reduce((s, d) => s + d.value, 0));
  let acc = 0;
  return (
    <div className="donut-wrap">
      <svg width="128" height="128" viewBox="0 0 100 100" style={{ transform: "rotate(-90deg)", flexShrink: 0 }}>
        <circle cx="50" cy="50" r={R} fill="none" stroke="var(--paper-2)" strokeWidth="15" />
        {data.map((d) => {
          const len = (d.value / tot) * C;
          const seg = (
            <circle key={d.label} cx="50" cy="50" r={R} fill="none" stroke={colors[d.tone] || "var(--accent)"}
              strokeWidth="15" strokeDasharray={`${len} ${C - len}`} strokeDashoffset={-acc}
              style={{ transition: "stroke-dasharray .25s, stroke-dashoffset .25s" }} />
          );
          acc += len;
          return seg;
        })}
      </svg>
      <div className="col" style={{ gap: 7 }}>
        {data.map((d) => (
          <span key={d.label} className="row center" style={{ gap: 8, fontSize: 12.5 }}>
            <span className={`dot ${d.tone}`}></span>
            {d.label} — <b>{d.value}</b>
            <span className="faint">({Math.round((d.value / tot) * 100)}%)</span>
          </span>
        ))}
      </div>
    </div>
  );
}

Object.assign(window, {
  Box, Btn, Field, Chip, Tag, Placeholder, Stat, Bar, Alert, Check, Hint, Seg, SentDot, ScreenHead,
  Toast, Donut,
});
