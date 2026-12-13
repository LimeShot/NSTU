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

function Btn({ children, variant = "", sm, onClick, title, disabled, style, type = "button" }) {
  return (
    <button type={type} className={`btn ${variant} ${sm ? "sm" : ""}`} onClick={onClick} title={title} disabled={disabled} style={style}>
      {children}
    </button>
  );
}

function Field({ label, value, placeholder, type, style, onChange, options = [], min, max, step, disabled }) {
  return (
    <div style={style}>
      {label && <label className="field-label">{label}</label>}
      {type === "select" ? (
        <select className="field" value={value} onChange={(e) => onChange && onChange(e.target.value)} disabled={disabled}>
          {options.map((option) => {
            const item = typeof option === "string" ? { value: option, label: option } : option;
            return <option key={item.value} value={item.value}>{item.label}</option>;
          })}
        </select>
      ) : (
        <input className="field" type={type || "text"} value={value ?? ""} placeholder={placeholder}
          min={min} max={max} step={step} disabled={disabled}
          onChange={(e) => onChange && onChange(type === "number" ? Number(e.target.value) : e.target.value)} />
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

function Check({ on, onClick, label }) {
  return (
    <button type="button" aria-pressed={Boolean(on)} aria-label={label}
      className={`checkbox ${on ? "on" : ""} ${onClick ? "clickable" : ""}`}
      onClick={onClick}>{on ? "✓" : ""}</button>
  );
}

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

Object.assign(window, {
  Box, Btn, Field, Chip, Tag, Placeholder, Stat, Bar, Alert, Check, Hint, Seg, SentDot, ScreenHead,
});
