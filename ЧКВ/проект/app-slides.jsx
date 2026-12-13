/* app-slides.jsx — каждое окно как слайд 1920x1080, вписанное целиком */
const SLIDES = [
  { id: "overview", n: "1", label: "Обзор проекта",       Comp: () => window.ScreenOverview },
  { id: "import",   n: "2", label: "Импорт данных",       Comp: () => window.ScreenImport },
  { id: "table",    n: "3", label: "Датасет",    Comp: () => window.ScreenTable },
  { id: "annotate", n: "4", label: "Ручная разметка",     Comp: () => window.ScreenAnnotate },
  { id: "generate", n: "5", label: "Настройка генерации", Comp: () => window.ScreenGenerate },
  { id: "review",   n: "6", label: "Проверка синтетических примеров",  Comp: () => window.ScreenReview },
  { id: "export",   n: "7", label: "Качество и экспорт",  Comp: () => window.ScreenExport },
];
const noop = () => {};

function Frame({ item }) {
  const Screen = item.Comp();
  return (
    <div className="frame">
      <div className="app" data-nav="side" style={{ minHeight: 0 }}>
        <aside className="sidebar">
          <div className="brand">Тон<span style={{ color: "var(--accent)" }}>·</span>лаб<small>генератор датасетов</small></div>
          <div className="brand-rule"></div>
          {SLIDES.map((x) => (
            <div key={x.id} className="nav-item" aria-current={x.id === item.id}>
              <span className="num">{x.n}</span><span>{x.label}</span>
            </div>
          ))}
          <div className="nav-foot">окно {item.n} из 7</div>
        </aside>
        <main className="main" style={{ overflow: "visible" }}>
          <Screen go={noop} />
        </main>
      </div>
    </div>
  );
}

const FRAME_W = 1360;
const FIT_W = 1840;   // usable width inside 1920 slide
const FIT_H = 1000;   // usable height inside 1080 slide

function fitFrames() {
  document.querySelectorAll(".slide").forEach((slide) => {
    const frame = slide.querySelector(".frame");
    if (!frame) return;
    frame.style.transform = "none";
    const h = frame.offsetHeight;
    const scale = Math.min(FIT_W / FRAME_W, FIT_H / h);
    frame.style.transform = `scale(${scale})`;
  });
}

function fitView() {
  const deck = document.querySelector(".deck");
  if (!deck) return;
  const z = Math.min(1, (window.innerWidth - 24) / 1920);
  deck.style.zoom = z;
}

function Deck() {
  React.useEffect(() => {
    const run = () => { fitFrames(); fitView(); };
    run();
    // re-fit after fonts settle
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(run);
    setTimeout(run, 250);
    window.addEventListener("resize", fitView);
    return () => window.removeEventListener("resize", fitView);
  }, []);

  return (
    <div className="deck">
      {SLIDES.map((it) => (
        <div className="slide" key={it.id}>
          <div className="slide-tag">{it.n} · {it.label}</div>
          <Frame item={it} />
        </div>
      ))}
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(<DemoProvider><Deck /></DemoProvider>);
