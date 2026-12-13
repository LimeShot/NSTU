/* app-print.jsx — renders all 7 windows stacked as print pages */
const NAV_P = [
  { id: "overview", n: "1", label: "Обзор проекта",       Comp: () => window.ScreenOverview },
  { id: "import",   n: "2", label: "Импорт данных",       Comp: () => window.ScreenImport },
  { id: "table",    n: "3", label: "Датасет",    Comp: () => window.ScreenTable },
  { id: "annotate", n: "4", label: "Ручная разметка",     Comp: () => window.ScreenAnnotate },
  { id: "generate", n: "5", label: "Настройка генерации", Comp: () => window.ScreenGenerate },
  { id: "review",   n: "6", label: "Проверка синтетических примеров",  Comp: () => window.ScreenReview },
  { id: "export",   n: "7", label: "Качество и экспорт",  Comp: () => window.ScreenExport },
];

const noop = () => {};

function Page({ item }) {
  const Screen = item.Comp();
  return (
    <div className="print-page">
      <div className="app" data-nav="side" style={{ minHeight: 0 }}>
        <aside className="sidebar">
          <div className="brand">Тон<span style={{ color: "var(--accent)" }}>·</span>лаб<small>генератор датасетов</small></div>
          <div className="brand-rule"></div>
          {NAV_P.map((x) => (
            <div key={x.id} className="nav-item" aria-current={x.id === item.id}>
              <span className="num">{x.n}</span><span>{x.label}</span>
            </div>
          ))}
          <div className="nav-foot"><br /></div>
        </aside>
        <main className="main" style={{ overflow: "visible" }}>
          <Screen go={noop} />
        </main>
      </div>
    </div>
  );
}

function PrintAll() {
  return <>{NAV_P.map((item) => <Page key={item.id} item={item} />)}</>;
}

ReactDOM.createRoot(document.getElementById("root")).render(<DemoProvider><PrintAll /></DemoProvider>);
