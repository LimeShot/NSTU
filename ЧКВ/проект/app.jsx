/* app.jsx — shell: sidebar nav + topbar + router + tweaks */
const { useState: useStateApp, useEffect: useEffectApp } = React;

const NAV = [
  { id: "overview", n: "1", label: "Обзор проекта", Comp: () => window.ScreenOverview },
  { id: "import", n: "2", label: "Импорт данных", Comp: () => window.ScreenImport },
  { id: "table", n: "3", label: "Датасет", Comp: () => window.ScreenTable },
  { id: "annotate", n: "4", label: "Ручная разметка", Comp: () => window.ScreenAnnotate },
  { id: "generate", n: "5", label: "Настройка генерации", Comp: () => window.ScreenGenerate },
  { id: "review", n: "6", label: "Проверка синтетических примеров", Comp: () => window.ScreenReview },
  { id: "export", n: "7", label: "Качество и экспорт", Comp: () => window.ScreenExport },
];

const TWEAK_DEFAULTS = /*EDITMODE-BEGIN*/{
  "nav": "side",
  "density": "regular",
  "fontSize": 15,
  "sketch": true,
  "accent": "#5b7fb5"
}/*EDITMODE-END*/;

const DENSITY = {
  compact:  { gap: "10px", pad: "12px", radius: "8px" },
  regular:  { gap: "16px", pad: "18px", radius: "14px 6px 12px 8px / 8px 12px 6px 14px" },
  comfy:    { gap: "22px", pad: "24px", radius: "16px 7px 14px 9px / 9px 14px 7px 16px" },
};

function App() {
  const [t, setTweak] = useTweaks(TWEAK_DEFAULTS);
  const { notice } = useDemo();
  const [route, setRoute] = useStateApp(() => {
    const h = (location.hash || "").replace("#", "");
    return NAV.some((x) => x.id === h) ? h : "overview";
  });

  useEffectApp(() => { location.hash = route; }, [route]);
  const go = (id) => { setRoute(id); document.querySelector(".main").scrollTop = 0; };

  // allow external navigation (browser back/forward + PPTX export driver)
  useEffectApp(() => {
    const onHash = () => {
      const h = (location.hash || "").replace("#", "");
      if (NAV.some((x) => x.id === h)) setRoute(h);
    };
    window.addEventListener("hashchange", onHash);
    window.__gotoScreen = (id) => { const ix = typeof id === "number" ? id : NAV.findIndex((x) => x.id === id); const it = NAV[ix < 0 ? 0 : ix]; if (it) setRoute(it.id); };
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  // apply tweak vars
  const d = DENSITY[t.density] || DENSITY.regular;
  const rootStyle = {
    "--gap": d.gap,
    "--pad": d.pad,
    "--fs": t.fontSize + "px",
    "--radius-hand": t.sketch ? d.radius : "6px",
    "--accent": t.accent,
  };

  const active = NAV.find((x) => x.id === route) || NAV[0];
  const Screen = active.Comp();

  const navList = (
    <>
      {NAV.map((item) => (
        <button
          key={item.id}
          className="nav-item"
          aria-current={route === item.id}
          onClick={() => go(item.id)}
        >
          <span className="num">{item.n}</span>
          <span>{item.label}</span>
        </button>
      ))}
    </>
  );

  return (
    <div className="app" data-nav={t.nav} style={rootStyle}>
      <div className="topbar">
        <span className="brand" style={{ fontSize: 24 }}>Тон<span style={{ color: t.accent }}>·</span>лаб</span>
        <span className="faint">Синтетика для анализа тональности · ru</span>
      </div>

      <aside className="sidebar">
        <div className="brand">
          Тон<span style={{ color: t.accent }}>·</span>лаб
          <small>генератор датасетов</small>
        </div>
        <div className="brand-rule"></div>
        {navList}
      </aside>

      <main className="main">
        <Screen go={go} />
      </main>

      {notice && <div className="toast" role="status">{notice}</div>}

      <TweaksPanel>
        <TweakSection label="Навигация" />
        <TweakRadio label="Расположение меню" value={t.nav}
          options={[{ value: "side", label: "Сбоку" }, { value: "topside", label: "Верх + сбоку" }]}
          onChange={(v) => setTweak("nav", v)} />
        <TweakSection label="Плотность и текст" />
        <TweakRadio label="Плотность" value={t.density}
          options={[{ value: "compact", label: "Плотно" }, { value: "regular", label: "Обычно" }, { value: "comfy", label: "Просторно" }]}
          onChange={(v) => setTweak("density", v)} />
        <TweakSlider label="Размер шрифта" value={t.fontSize} min={13} max={18} step={1} unit="px"
          onChange={(v) => setTweak("fontSize", v)} />
        <TweakSection label="Стиль" />
        <TweakToggle label="Эскизные рамки" value={t.sketch}
          onChange={(v) => setTweak("sketch", v)} />
        <TweakColor label="Акцент" value={t.accent}
          options={["#5b7fb5", "#3f8f6b", "#b5743f", "#8a6cb5", "#2b2b2b"]}
          onChange={(v) => setTweak("accent", v)} />
      </TweaksPanel>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(<DemoProvider><App /></DemoProvider>);
