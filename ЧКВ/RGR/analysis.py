"""
РГР по ЧКВ — статистический анализ датасета Online Shoppers Purchasing Intention.

Гипотезы:
  H1 (логистическая регрессия): метрики вовлечённости влияют на вероятность покупки (Revenue).
  H2 (ANOVA/Краскела-Уоллиса + хи-квадрат): тип посетителя связан с вовлечённостью и конверсией.
  H3 (PCA/факторный анализ): поведенческие метрики сводятся к нескольким латентным факторам.
  H4 (k-means): сессии разбиваются на поведенческие сегменты с разной конверсией.

Запуск:  .venv/bin/python analysis.py
Вывод:   figures/*.png  и  results/results.txt
"""
import os
import numpy as np
import pandas as pd
import scipy.stats as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans
from sklearn.metrics import roc_auc_score, silhouette_score

sns.set_theme(style="whitegrid")
RND = 42
os.makedirs("figures", exist_ok=True)
os.makedirs("results", exist_ok=True)

# Дублируем весь текстовый вывод в файл результатов
_log = open("results/results.txt", "w", encoding="utf-8")
def out(*args):
    line = " ".join(str(a) for a in args)
    print(line)
    _log.write(line + "\n")

# Числовые поведенческие метрики (предикторы вовлечённости)
NUMERIC = [
    "Administrative", "Administrative_Duration",
    "Informational", "Informational_Duration",
    "ProductRelated", "ProductRelated_Duration",
    "BounceRates", "ExitRates", "PageValues", "SpecialDay",
]
# Ядро предикторов для H1
H1_PREDICTORS = ["ProductRelated_Duration", "PageValues", "BounceRates", "ExitRates"]


def section(title):
    out("\n" + "=" * 70)
    out(title)
    out("=" * 70)


# ---------------------------------------------------------------------------
# Этап A. Загрузка и предобработка
# ---------------------------------------------------------------------------
section("ЭТАП A. ЗАГРУЗКА И ПРЕДОБРАБОТКА")
df = pd.read_csv("data/online_shoppers_intention.csv")
out("Исходный размер:", df.shape)

dups = df.duplicated().sum()
df = df.drop_duplicates().reset_index(drop=True)
out(f"Удалено полных дубликатов: {dups}. Размер после очистки: {df.shape}")
out("Пропусков:", int(df.isnull().sum().sum()))

df["Revenue_int"] = df["Revenue"].astype(int)
out("Доля сессий с покупкой (Revenue=True): %.4f" % df["Revenue_int"].mean())
out("Распределение VisitorType:", df["VisitorType"].value_counts().to_dict())


# ---------------------------------------------------------------------------
# Этап B. Описательная статистика  (раздел отчёта 3.1)
# ---------------------------------------------------------------------------
section("ЭТАП B. ОПИСАТЕЛЬНАЯ СТАТИСТИКА")

def ci95(series):
    s = series.dropna()
    n = len(s)
    se = s.std(ddof=1) / np.sqrt(n)
    h = se * st.t.ppf(0.975, n - 1)
    return s.mean() - h, s.mean() + h

rows = []
for col in NUMERIC:
    s = df[col]
    lo, hi = ci95(s)
    rows.append({
        "Переменная": col,
        "min": round(s.min(), 3), "max": round(s.max(), 3),
        "mean": round(s.mean(), 3), "std": round(s.std(ddof=1), 3),
        "CI95_low": round(lo, 3), "CI95_high": round(hi, 3),
        "skew": round(s.skew(), 2),
    })
desc = pd.DataFrame(rows)
out("\nОписательная статистика числовых метрик (с 95% ДИ для среднего):")
out(desc.to_string(index=False))
desc.to_csv("results/descriptive_stats.csv", index=False)

# Проверка нормальности (Shapiro на подвыборке, т.к. n велик)
section("Проверка нормальности (Shapiro-Wilk, подвыборка n=2000)")
norm_rows = []
for col in NUMERIC:
    sample = df[col].sample(min(2000, len(df)), random_state=RND)
    W, p = st.shapiro(sample)
    norm_rows.append({"Переменная": col, "Shapiro_W": round(W, 3),
                      "p_value": f"{p:.2e}", "Нормальное?": "нет" if p < 0.05 else "да"})
norm = pd.DataFrame(norm_rows)
out(norm.to_string(index=False))
out("\nВывод: распределения сильно скошены и не нормальны =>",
    "используем непараметрические критерии (Краскела-Уоллиса, Манна-Уитни) и",
    "логистическую регрессию (не требует нормальности предикторов).")

# --- Графики описательной статистики ---
# 1) Гистограммы ключевых метрик
fig, axes = plt.subplots(2, 2, figsize=(11, 8))
for ax, col in zip(axes.ravel(), H1_PREDICTORS):
    sns.histplot(df[col], bins=50, ax=ax, color="steelblue")
    ax.set_title(col)
fig.suptitle("Распределения ключевых поведенческих метрик")
fig.tight_layout()
fig.savefig("figures/01_histograms.png", dpi=130)
plt.close(fig)

# 2) Корреляционная матрица
fig, ax = plt.subplots(figsize=(9, 7))
corr = df[NUMERIC + ["Revenue_int"]].corr(method="spearman")
sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=ax,
            annot_kws={"size": 7})
ax.set_title("Корреляционная матрица (Spearman)")
fig.tight_layout()
fig.savefig("figures/02_correlation.png", dpi=130)
plt.close(fig)

# 3) Boxplot ProductRelated_Duration по Revenue
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
sns.boxplot(data=df, x="Revenue", y="ProductRelated_Duration", ax=axes[0], showfliers=False)
axes[0].set_title("Время на товарных страницах vs покупка")
sns.boxplot(data=df, x="Revenue", y="PageValues", ax=axes[1], showfliers=False)
axes[1].set_title("PageValues vs покупка")
fig.tight_layout()
fig.savefig("figures/03_boxplots_revenue.png", dpi=130)
plt.close(fig)


# ---------------------------------------------------------------------------
# Этап C. Проверка гипотез  (раздел отчёта 3.2)
# ---------------------------------------------------------------------------

# ===== H1: логистическая регрессия =====
section("H1. ЛОГИСТИЧЕСКАЯ РЕГРЕССИЯ: метрики вовлечённости -> Revenue")

X = df[H1_PREDICTORS].copy()
# Лог-преобразование длительности (сильно скошена) для устойчивости
X["ProductRelated_Duration"] = np.log1p(X["ProductRelated_Duration"])
Xz = pd.DataFrame(StandardScaler().fit_transform(X), columns=X.columns)  # стандартизация
y = df["Revenue_int"].values

# Проверка мультиколлинеарности (VIF)
out("\nПроверка мультиколлинеарности (VIF):")
Xc = sm.add_constant(Xz)
for i, name in enumerate(Xc.columns):
    out(f"  {name:28s} VIF = {variance_inflation_factor(Xc.values, i):.2f}")

model = sm.Logit(y, Xc).fit(disp=False)
out("\nРезультаты логистической регрессии (предикторы стандартизованы):")
out(model.summary2().tables[1].round(4).to_string())
out(f"\nPseudo R2 (McFadden): {model.prsquared:.4f}")
out(f"LLR p-value (модель в целом): {model.llr_pvalue:.3e}")

pred_prob = model.predict(Xc)
out(f"ROC-AUC: {roc_auc_score(y, pred_prob):.4f}")

out("\nОтношения шансов (Odds Ratio) на +1 СКО предиктора:")
or_tab = pd.DataFrame({
    "OR": np.exp(model.params),
    "p_value": model.pvalues,
}).round(4)
out(or_tab.to_string())

# График коэффициентов (OR)
fig, ax = plt.subplots(figsize=(8, 4.5))
coef = model.params.drop("const")
conf = model.conf_int().drop("const")
or_vals = np.exp(coef)
err = np.array([or_vals - np.exp(conf[0]), np.exp(conf[1]) - or_vals])
ax.errorbar(or_vals, range(len(or_vals)), xerr=err, fmt="o", color="darkred", capsize=4)
ax.axvline(1, ls="--", color="gray")
ax.set_yticks(range(len(or_vals)))
ax.set_yticklabels(or_vals.index)
ax.set_xlabel("Odds Ratio (95% ДИ)")
ax.set_title("H1: влияние метрик на шансы покупки")
fig.tight_layout()
fig.savefig("figures/04_h1_odds_ratio.png", dpi=130)
plt.close(fig)


# ===== H2: различия по типу посетителя =====
section("H2. ТИП ПОСЕТИТЕЛЯ: вовлечённость и конверсия")

# H2a: ProductRelated_Duration по VisitorType — непараметрический ANOVA (Краскела-Уоллиса)
groups = [g["ProductRelated_Duration"].values for _, g in df.groupby("VisitorType")]
H, p_kw = st.kruskal(*groups)
out(f"\nКраскела-Уоллиса (ProductRelated_Duration ~ VisitorType): H={H:.2f}, p={p_kw:.3e}")
# Levene (равенство дисперсий) — для информации
W_lev, p_lev = st.levene(*groups)
out(f"Levene (равенство дисперсий): W={W_lev:.2f}, p={p_lev:.3e}")
med = df.groupby("VisitorType")["ProductRelated_Duration"].median().round(1)
out("Медианы по группам:", med.to_dict())

# H2b: VisitorType x Revenue — хи-квадрат
ct = pd.crosstab(df["VisitorType"], df["Revenue"])
chi2, p_chi, dof, exp = st.chi2_contingency(ct)
n = ct.values.sum()
cramers_v = np.sqrt(chi2 / (n * (min(ct.shape) - 1)))
out(f"\nХи-квадрат (VisitorType x Revenue): chi2={chi2:.2f}, dof={dof}, p={p_chi:.3e}")
out(f"Cramér's V (величина эффекта): {cramers_v:.3f}")
conv = df.groupby("VisitorType")["Revenue_int"].mean().round(4)
out("Конверсия по группам:", conv.to_dict())

# График конверсии по типу посетителя
fig, ax = plt.subplots(figsize=(7, 4.5))
conv.sort_values().plot(kind="bar", ax=ax, color="seagreen")
ax.set_ylabel("Доля покупок (конверсия)")
ax.set_title("H2: конверсия по типу посетителя")
ax.tick_params(axis="x", rotation=15)
fig.tight_layout()
fig.savefig("figures/05_h2_conversion.png", dpi=130)
plt.close(fig)


# ===== H3: PCA / факторный анализ =====
section("H3. PCA / ФАКТОРНЫЙ АНАЛИЗ поведенческих метрик")

Xpca = StandardScaler().fit_transform(df[NUMERIC])
# Тест Бартлетта и KMO
from numpy.linalg import det
corr_m = np.corrcoef(Xpca, rowvar=False)
n_obs, p_var = Xpca.shape
chi_bart = -(n_obs - 1 - (2 * p_var + 5) / 6) * np.log(det(corr_m))
dof_bart = p_var * (p_var - 1) / 2
p_bart = st.chi2.sf(chi_bart, dof_bart)
out(f"\nТест сферичности Бартлетта: chi2={chi_bart:.1f}, dof={int(dof_bart)}, p={p_bart:.3e}")

# KMO
inv_corr = np.linalg.inv(corr_m)
partial = -inv_corr / np.sqrt(np.outer(np.diag(inv_corr), np.diag(inv_corr)))
np.fill_diagonal(partial, 0)
np.fill_diagonal(corr_m, 0)
kmo = (corr_m**2).sum() / ((corr_m**2).sum() + (partial**2).sum())
out(f"Мера выборочной адекватности KMO: {kmo:.3f}")

pca = PCA().fit(Xpca)
evr = pca.explained_variance_ratio_
out("\nОбъяснённая дисперсия по компонентам:")
for i, v in enumerate(evr, 1):
    out(f"  PC{i}: {v*100:5.1f}%  (накопл. {evr[:i].sum()*100:5.1f}%)")
n_keep = int((pca.explained_variance_ > 1).sum())  # критерий Кайзера
out(f"Компонент с собственным значением > 1 (критерий Кайзера): {n_keep}")

# Нагрузки первых компонент
load = pd.DataFrame(
    pca.components_[:n_keep].T * np.sqrt(pca.explained_variance_[:n_keep]),
    index=NUMERIC, columns=[f"PC{i+1}" for i in range(n_keep)],
).round(2)
out("\nФакторные нагрузки (первые компоненты):")
out(load.to_string())

# Scree plot
fig, ax = plt.subplots(figsize=(7, 4.5))
ax.plot(range(1, len(evr) + 1), pca.explained_variance_, "o-", color="purple")
ax.axhline(1, ls="--", color="gray", label="критерий Кайзера (=1)")
ax.set_xlabel("Компонента")
ax.set_ylabel("Собственное значение")
ax.set_title("H3: график каменистой осыпи (scree plot)")
ax.legend()
fig.tight_layout()
fig.savefig("figures/06_h3_scree.png", dpi=130)
plt.close(fig)


# ===== H4: кластеризация k-means =====
section("H4. КЛАСТЕРНЫЙ АНАЛИЗ (k-means) поведенческих сегментов")

Xk = StandardScaler().fit_transform(df[NUMERIC])
inertia, sil = [], []
Ks = range(2, 8)
for k in Ks:
    km = KMeans(n_clusters=k, random_state=RND, n_init=10).fit(Xk)
    inertia.append(km.inertia_)
    sil.append(silhouette_score(Xk[:3000], km.labels_[:3000]))
best_k = list(Ks)[int(np.argmax(sil))]
out(f"\nСилуэт по k: {dict(zip(Ks, np.round(sil,3)))}")
out(f"Выбрано число кластеров k={best_k} (макс. силуэт)")

km = KMeans(n_clusters=best_k, random_state=RND, n_init=10).fit(Xk)
df["cluster"] = km.labels_
prof = df.groupby("cluster")[NUMERIC].mean().round(2)
conv_cl = df.groupby("cluster")["Revenue_int"].mean().round(4)
size_cl = df["cluster"].value_counts().sort_index()
out("\nПрофили кластеров (средние по метрикам):")
out(prof.to_string())
out("\nРазмер кластеров:", size_cl.to_dict())
out("Конверсия по кластерам:", conv_cl.to_dict())

# Метод локтя + силуэт
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
axes[0].plot(list(Ks), inertia, "o-")
axes[0].set_title("Метод локтя"); axes[0].set_xlabel("k"); axes[0].set_ylabel("Inertia")
axes[1].plot(list(Ks), sil, "o-", color="orange")
axes[1].set_title("Силуэт"); axes[1].set_xlabel("k"); axes[1].set_ylabel("Silhouette")
fig.tight_layout()
fig.savefig("figures/07_h4_kmeans_selection.png", dpi=130)
plt.close(fig)

# Конверсия по кластерам
fig, ax = plt.subplots(figsize=(7, 4.5))
conv_cl.plot(kind="bar", ax=ax, color="teal")
ax.set_ylabel("Конверсия"); ax.set_xlabel("Кластер")
ax.set_title("H4: конверсия по поведенческим сегментам")
fig.tight_layout()
fig.savefig("figures/08_h4_cluster_conversion.png", dpi=130)
plt.close(fig)


# ---------------------------------------------------------------------------
section("ГОТОВО")
out("Текстовые результаты: results/results.txt и results/descriptive_stats.csv")
out("Графики сохранены в figures/ (8 файлов).")
_log.close()
