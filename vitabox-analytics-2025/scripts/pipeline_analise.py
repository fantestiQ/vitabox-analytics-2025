"""
Pipeline completo de limpeza, validação, análise e visualização — VitaBox 2025.

Lê os CSVs brutos em data/raw/, executa o tratamento documentado, salva as bases
tratadas em data/processed/, roda validações de integridade (anti-fan-out) e gera
os 4 gráficos executivos em assets/.
"""
import os
import json
import unicodedata
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
from matplotlib.patches import Patch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
os.makedirs(PROC_DIR, exist_ok=True)
os.makedirs(ASSETS_DIR, exist_ok=True)


def strip_accents_lower(val) -> str:
    if pd.isna(val):
        return ""
    s = str(val).strip()
    if not s:
        return ""
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def parse_mixed_date(series: pd.Series) -> pd.Series:
    """Converte datas mistas YYYY-MM-DD e DD/MM/YYYY de forma segura (sem inversão dia/mês)."""
    s = series.astype(str).str.strip()
    iso_mask = s.str.match(r"^\d{4}-\d{2}-\d{2}$")
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    out.loc[iso_mask] = pd.to_datetime(s.loc[iso_mask], format="%Y-%m-%d", errors="coerce")
    out.loc[~iso_mask] = pd.to_datetime(s.loc[~iso_mask], format="%d/%m/%Y", errors="coerce")
    if out.isna().any():
        raise ValueError(f"Datas não reconhecidas: {s[out.isna()].unique()[:5]}")
    return out


ESTADO_MAP = {
    "sp": "SP", "sao paulo": "SP",
    "rj": "RJ", "rio de janeiro": "RJ",
    "mg": "MG", "minas gerais": "MG",
    "pr": "PR", "parana": "PR",
    "rs": "RS", "rio grande do sul": "RS",
    "ba": "BA", "bahia": "BA",
    "sc": "SC", "santa catarina": "SC",
    "df": "DF", "distrito federal": "DF",
    "go": "GO", "goias": "GO",
    "pe": "PE", "pernambuco": "PE",
}
PLANO_MAP = {
    "basico": "Básico",
    "intermediario": "Intermediário",
    "premium": "Premium",
}
CANAL_MAP = {
    "": "Não informado",
    "organico/seo": "Orgânico/SEO",
    "indicacao": "Indicação",
    "instagram ads": "Instagram Ads",
    "google ads": "Google Ads",
}
MOTIVO_MAP = {
    "": "Não informado",
    "preco / custo-beneficio": "Preço / custo-benefício",
    "falta de uso / acumulo de produtos": "Falta de uso / acúmulo de produtos",
    "problemas na entrega": "Problemas na entrega",
    "outros": "Outros",
}


def fmt_brl(val: float) -> str:
    return f"R$ {val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def run_pipeline():
    # ------------------------------------------------------------------
    # 1. Carga dos dados brutos
    # ------------------------------------------------------------------
    cli_raw = pd.read_csv(os.path.join(RAW_DIR, "clientes.csv"), dtype=str, keep_default_na=False)
    ped_raw = pd.read_csv(os.path.join(RAW_DIR, "pedidos.csv"), dtype=str, keep_default_na=False)
    can_raw = pd.read_csv(os.path.join(RAW_DIR, "cancelamentos.csv"), dtype=str, keep_default_na=False)

    # Impacto bruto (antes da limpeza) para quantificar R1/R2/R3
    raw_gross_sum = (
        ped_raw["valor_bruto"].astype(float) - ped_raw["desconto"].astype(float)
    ).sum()
    raw_pago_with_dups = (
        ped_raw.loc[ped_raw["status"].str.strip().str.lower() == "pago"]
        .assign(vl=lambda d: d["valor_bruto"].astype(float) - d["desconto"].astype(float))["vl"]
        .sum()
    )

    # ------------------------------------------------------------------
    # 2. Limpeza de clientes.csv
    # ------------------------------------------------------------------
    cli = pd.DataFrame({
        "cliente_id": cli_raw["cliente_id"].str.strip(),
        "data_cadastro": parse_mixed_date(cli_raw["data_cadastro"]),
        "estado": cli_raw["estado"].map(strip_accents_lower).map(ESTADO_MAP),
        "canal_aquisicao": cli_raw["canal_aquisicao"].map(strip_accents_lower).map(CANAL_MAP),
        "plano": cli_raw["plano"].map(strip_accents_lower).map(PLANO_MAP),
    })
    assert cli["cliente_id"].is_unique, "cliente_id duplicado em clientes.csv"
    assert cli[["estado", "canal_aquisicao", "plano"]].notna().all().all(), "Categoria não mapeada em clientes"
    n_canal_nulo = int((cli["canal_aquisicao"] == "Não informado").sum())

    # ------------------------------------------------------------------
    # 3. Limpeza de pedidos.csv
    # ------------------------------------------------------------------
    ped_all = pd.DataFrame({
        "pedido_id": ped_raw["pedido_id"].str.strip(),
        "cliente_id": ped_raw["cliente_id"].str.strip(),
        "data_pedido": parse_mixed_date(ped_raw["data_pedido"]),
        "valor_bruto": ped_raw["valor_bruto"].astype(float),
        "desconto": ped_raw["desconto"].astype(float),
        "status": ped_raw["status"].str.strip().str.lower(),
    })
    n_ped_raw = len(ped_all)
    ped_dedup = ped_all.drop_duplicates(subset=["pedido_id"], keep="first").copy()
    n_dups = n_ped_raw - len(ped_dedup)
    ped_dedup["valor_liquido"] = (ped_dedup["valor_bruto"] - ped_dedup["desconto"]).round(2)

    status_counts = ped_dedup["status"].value_counts().to_dict()
    is_pago = ped_dedup["status"] == "pago"
    is_anomalia = is_pago & (ped_dedup["valor_bruto"] <= 0)
    ped_excecoes = ped_dedup.loc[is_anomalia].copy()
    ped_valid = ped_dedup.loc[is_pago & (ped_dedup["valor_bruto"] > 0)].copy()

    # ------------------------------------------------------------------
    # 4. Limpeza de cancelamentos.csv
    # ------------------------------------------------------------------
    can = pd.DataFrame({
        "cliente_id": can_raw["cliente_id"].str.strip(),
        "data_cancelamento": parse_mixed_date(can_raw["data_cancelamento"]),
        "motivo_informado": can_raw["motivo_informado"].map(strip_accents_lower).map(MOTIVO_MAP),
    })
    assert can["cliente_id"].is_unique, "cliente_id duplicado em cancelamentos.csv"
    assert can["motivo_informado"].notna().all(), "Motivo não mapeado em cancelamentos"
    n_motivo_nulo = int((can["motivo_informado"] == "Não informado").sum())

    # ------------------------------------------------------------------
    # 5. Cruzamentos íntegros (validação anti-fan-out)
    # ------------------------------------------------------------------
    cli_full = cli.merge(can, on="cliente_id", how="left", validate="one_to_one")
    cli_full["churn"] = cli_full["data_cancelamento"].notna()
    cli_full["tempo_ativo_dias"] = (cli_full["data_cancelamento"] - cli_full["data_cadastro"]).dt.days

    # Verifica coerência temporal
    assert (cli_full.loc[cli_full["churn"], "tempo_ativo_dias"] >= 0).all()

    ped_enriched = ped_valid.merge(
        cli_full[["cliente_id", "estado", "canal_aquisicao", "plano", "data_cadastro", "data_cancelamento", "churn"]],
        on="cliente_id",
        how="left",
        validate="many_to_one",
    )
    assert len(ped_enriched) == len(ped_valid), "Fan-out detectado no JOIN de pedidos!"
    assert abs(ped_enriched["valor_liquido"].sum() - ped_valid["valor_liquido"].sum()) < 1e-6
    assert (ped_enriched["data_pedido"] >= ped_enriched["data_cadastro"]).all()
    churn_mask = ped_enriched["churn"]
    assert (ped_enriched.loc[churn_mask, "data_pedido"] <= ped_enriched.loc[churn_mask, "data_cancelamento"]).all()

    # Salva bases tratadas
    cli_full.to_csv(os.path.join(PROC_DIR, "clientes_limpo.csv"), index=False, encoding="utf-8")
    ped_enriched.drop(columns=["data_cadastro", "data_cancelamento"]).to_csv(
        os.path.join(PROC_DIR, "pedidos_limpo.csv"), index=False, encoding="utf-8"
    )
    ped_excecoes.to_csv(os.path.join(PROC_DIR, "pedidos_excecoes.csv"), index=False, encoding="utf-8")
    can.to_csv(os.path.join(PROC_DIR, "cancelamentos_limpo.csv"), index=False, encoding="utf-8")

    # ------------------------------------------------------------------
    # 6. Cálculo das métricas executivas
    # ------------------------------------------------------------------
    ped_enriched["mes"] = ped_enriched["data_pedido"].dt.month
    ped_enriched["semestre"] = np.where(ped_enriched["mes"] <= 6, "H1", "H2")

    mensal = (
        ped_enriched.groupby("mes", as_index=False)
        .agg(
            pedidos=("pedido_id", "count"),
            receita_bruta=("valor_bruto", "sum"),
            descontos=("desconto", "sum"),
            receita_liquida=("valor_liquido", "sum"),
        )
    )
    mensal["ticket_medio"] = mensal["receita_liquida"] / mensal["pedidos"]

    sem = (
        ped_enriched.groupby("semestre", as_index=False)
        .agg(pedidos=("pedido_id", "count"), receita_liquida=("valor_liquido", "sum"))
    )
    sem["ticket_medio"] = sem["receita_liquida"] / sem["pedidos"]

    # Canal: clientes, churn e receita acumulada
    rec_canal = ped_enriched.groupby("canal_aquisicao", as_index=False).agg(
        pedidos=("pedido_id", "count"), receita_liquida=("valor_liquido", "sum")
    )
    canal_df = (
        cli_full.groupby("canal_aquisicao", as_index=False)
        .agg(clientes=("cliente_id", "count"), cancelamentos=("churn", "sum"))
        .merge(rec_canal, on="canal_aquisicao", how="left")
    )
    canal_df["churn_pct"] = canal_df["cancelamentos"] / canal_df["clientes"] * 100
    canal_df["receita_por_cliente"] = canal_df["receita_liquida"] / canal_df["clientes"]
    canal_df = canal_df.sort_values("receita_liquida", ascending=False).reset_index(drop=True)

    # Plano
    rec_plano = ped_enriched.groupby("plano", as_index=False).agg(
        pedidos=("pedido_id", "count"), receita_liquida=("valor_liquido", "sum")
    )
    plano_df = (
        cli_full.groupby("plano", as_index=False)
        .agg(clientes=("cliente_id", "count"), cancelamentos=("churn", "sum"))
        .merge(rec_plano, on="plano", how="left")
    )
    plano_df["churn_pct"] = plano_df["cancelamentos"] / plano_df["clientes"] * 100
    plano_df["ticket_medio"] = plano_df["receita_liquida"] / plano_df["pedidos"]
    plano_order = ["Básico", "Intermediário", "Premium"]
    plano_df["ordem"] = plano_df["plano"].map({p: i for i, p in enumerate(plano_order)})
    plano_df = plano_df.sort_values("ordem").drop(columns=["ordem"]).reset_index(drop=True)

    # Estado
    uf_df = (
        cli_full.groupby("estado", as_index=False)
        .agg(clientes=("cliente_id", "count"), cancelamentos=("churn", "sum"))
    )
    uf_df["churn_pct"] = uf_df["cancelamentos"] / uf_df["clientes"] * 100
    uf_df["share_clientes_pct"] = uf_df["clientes"] / len(cli_full) * 100
    uf_df = uf_df.sort_values("clientes", ascending=False).reset_index(drop=True)

    # Cancelamentos e motivos
    can_full = cli_full[cli_full["churn"]].copy()
    motivos_df = (
        can_full.groupby("motivo_informado", as_index=False)
        .agg(qtd=("cliente_id", "count"))
    )
    motivos_df["pct"] = motivos_df["qtd"] / len(can_full) * 100
    motivos_df = motivos_df.sort_values("qtd", ascending=False).reset_index(drop=True)

    rj_entrega_n = int(((can_full["estado"] == "RJ") & (can_full["motivo_informado"] == "Problemas na entrega")).sum())
    rj_tot_can = int((can_full["estado"] == "RJ").sum())
    nao_rj_entrega_n = int(((can_full["estado"] != "RJ") & (can_full["motivo_informado"] == "Problemas na entrega")).sum())
    nao_rj_tot_can = int((can_full["estado"] != "RJ").sum())

    tenure_s = can_full["tempo_ativo_dias"]
    tot_rev = float(ped_enriched["valor_liquido"].sum())
    tot_orders = int(len(ped_enriched))
    ticket_anual = tot_rev / tot_orders

    # Relatório no console
    print("=== AUDITORIA DE QUALIDADE (ANTES vs DEPOIS) ===")
    print(f"Linhas brutas em pedidos.csv:          {n_ped_raw:,}")
    print(f"Duplicidades exatas removidas:         {n_dups:,} -> {len(ped_dedup):,} únicos")
    print(f"Status (únicos):                       {status_counts}")
    print(f"Anomalias 'pago' (bruto <= 0):         {len(ped_excecoes):,} -> {tot_orders:,} pedidos válidos")
    print(f"Receita líquida bruta (sem filtros):   {fmt_brl(raw_gross_sum)}")
    print(f"Receita 'pago' com duplicatas/anomal.: {fmt_brl(raw_pago_with_dups)}")
    print(f"Receita líquida final auditada:        {fmt_brl(tot_rev)}")
    print(f"Distorção evitada (bruto vs final):    {fmt_brl(raw_gross_sum - tot_rev)} ({(raw_gross_sum/tot_rev - 1)*100:.1f}%)")
    print(f"Distorção evitada (dups+anomalias):    {fmt_brl(raw_pago_with_dups - tot_rev)} ({(raw_pago_with_dups/tot_rev - 1)*100:.2f}%)")
    print(f"Nulos tratados canal_aquisicao:        {n_canal_nulo} ({n_canal_nulo/len(cli_full)*100:.1f}%)")
    print(f"Nulos tratados motivo_informado:       {n_motivo_nulo} ({n_motivo_nulo/len(can_full)*100:.1f}%)")

    print("\n=== KPIs PRINCIPAIS (2025) ===")
    print(f"Receita Líquida Total: {fmt_brl(tot_rev)} | Pedidos Válidos: {tot_orders:,} | Ticket Médio: {fmt_brl(ticket_anual)}")
    print(f"Clientes: {len(cli_full):,} | Cancelamentos: {len(can_full):,} | Churn Geral: {len(can_full)/len(cli_full)*100:.1f}%")
    print("\nSemestres:\n", sem.to_string(index=False))
    print("\nMensal:\n", mensal.to_string(index=False))
    print("\nCanais:\n", canal_df.to_string(index=False))
    print("\nPlanos:\n", plano_df.to_string(index=False))
    print("\nEstados:\n", uf_df.to_string(index=False))
    print("\nMotivos:\n", motivos_df.to_string(index=False))
    print(f"\nEntrega no RJ: {rj_entrega_n}/{rj_tot_can} ({rj_entrega_n/rj_tot_can*100:.1f}%) vs Demais UFs: {nao_rj_entrega_n}/{nao_rj_tot_can} ({nao_rj_entrega_n/nao_rj_tot_can*100:.1f}%)")
    print(f"Tempo ativo (dias) -> Média: {tenure_s.mean():.1f} | Mediana: {tenure_s.median():.1f} | Q1: {tenure_s.quantile(0.25):.1f} | Q3: {tenure_s.quantile(0.75):.1f} | Min: {tenure_s.min():.0f} | Max: {tenure_s.max():.0f}")

    # Salva JSON resumo para consumo direto pelo gerador de PDF / README
    summary = {
        "raw_gross_sum": round(float(raw_gross_sum), 2),
        "raw_pago_with_dups": round(float(raw_pago_with_dups), 2),
        "tot_rev": round(tot_rev, 2),
        "tot_orders": tot_orders,
        "ticket_anual": round(ticket_anual, 2),
        "n_dups": n_dups,
        "n_ped_raw": n_ped_raw,
        "n_ped_dedup": int(len(ped_dedup)),
        "n_excecoes": int(len(ped_excecoes)),
        "status_counts": status_counts,
        "n_canal_nulo": n_canal_nulo,
        "n_motivo_nulo": n_motivo_nulo,
        "rj_entrega_n": rj_entrega_n,
        "rj_tot_can": rj_tot_can,
        "nao_rj_entrega_n": nao_rj_entrega_n,
        "nao_rj_tot_can": nao_rj_tot_can,
        "tenure_mean": round(float(tenure_s.mean()), 1),
        "tenure_median": round(float(tenure_s.median()), 1),
        "tenure_q1": round(float(tenure_s.quantile(0.25)), 1),
        "tenure_q3": round(float(tenure_s.quantile(0.75)), 1),
        "tenure_min": int(tenure_s.min()),
        "tenure_max": int(tenure_s.max()),
        "mensal": mensal.to_dict(orient="records"),
        "semestres": sem.to_dict(orient="records"),
        "canais": canal_df.to_dict(orient="records"),
        "planos": plano_df.to_dict(orient="records"),
        "estados": uf_df.to_dict(orient="records"),
        "motivos": motivos_df.to_dict(orient="records"),
    }
    with open(os.path.join(PROC_DIR, "resumo_metricas.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    # ------------------------------------------------------------------
    # 7. Geração dos 4 gráficos executivos (220 DPI, sem parse LaTeX)
    # ------------------------------------------------------------------
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "text.parse_math": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    })
    GREEN_DARK = "#14532D"
    GREEN_MAIN = "#15803D"
    SLATE_LIGHT = "#94A3B8"
    RED_ALERT = "#B91C1C"
    AMBER = "#B45309"

    def br_num(val, dec=1):
        return f"{val:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")

    meses_lbl = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]

    # --- Gráfico 1: Receita líquida mensal e Ticket médio ---
    fig, ax1 = plt.subplots(figsize=(10.5, 5.0), dpi=220)
    rev_k = mensal["receita_liquida"].values / 1000.0
    bar_colors = [
        GREEN_DARK if i == 2 else (RED_ALERT if i == 10 else ("#166534" if i < 6 else "#64748B"))
        for i in range(12)
    ]
    bars = ax1.bar(meses_lbl, rev_k, color=bar_colors, width=0.62, zorder=3)
    ax1.set_ylim(0, 250)
    ax1.set_ylabel("Receita Líquida (R$ mil)", fontsize=10, color="#1E293B", fontweight="bold")
    ax1.yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"R$ {int(x)}k"))
    ax1.grid(axis="y", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=0)

    for i, b in enumerate(bars):
        ax1.text(
            b.get_x() + b.get_width() / 2,
            b.get_height() + 4.0,
            f"{br_num(rev_k[i], 1)}k",
            ha="center", va="bottom", fontsize=7.9,
            fontweight="bold" if i in (2, 10) else "normal",
            color=RED_ALERT if i == 10 else (GREEN_DARK if i == 2 else "#334155"),
            zorder=6,
        )

    ax1.axvline(5.5, color="#94A3B8", linestyle=":", linewidth=1.3, zorder=2)
    ax1.text(
        2.5, 234, "1º Semestre: R$ 1.111,5k (TM R$ 162,50)",
        ha="center", va="center", fontsize=8.4, fontweight="bold", color=GREEN_DARK,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#F0FDF4", edgecolor="#BBF7D0", lw=0.9),
    )
    ax1.text(
        8.5, 234, "2º Semestre: R$ 942,8k (TM R$ 154,00 | −15,2%)",
        ha="center", va="center", fontsize=8.4, fontweight="bold", color="#334155",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#F1F5F9", edgecolor="#CBD5E1", lw=0.9),
    )

    ax2 = ax1.twinx()
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_color("#CBD5E1")
    ax2.plot(meses_lbl, mensal["ticket_medio"].values, color=AMBER, marker="o", linewidth=2.2, markersize=5.5, zorder=5)
    ax2.set_ylim(125, 185)
    ax2.set_ylabel("Ticket Médio (R$)", fontsize=10, color=AMBER, fontweight="bold")
    ax2.yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"R$ {int(x)}"))
    ax2.tick_params(axis="y", colors=AMBER)

    fig.suptitle("Evolução Mensal da Receita Líquida e Ticket Médio — VitaBox (2025)",
                 fontsize=12.6, fontweight="bold", color="#0F172A", x=0.055, ha="left", y=0.96)
    ax1.set_title("Pico em março (R$ 196,4k) e recuo de 26,1% até o vale de novembro (R$ 145,2k)  |  Pedidos 'pago' válidos (n = 12.962)",
                  fontsize=8.9, color="#475569", loc="left", pad=12)

    legend_handles = [
        Patch(facecolor="#166534", label="Receita 1º sem."),
        Patch(facecolor="#64748B", label="Receita 2º sem."),
        Patch(facecolor=GREEN_DARK, label="Pico (março)"),
        Patch(facecolor=RED_ALERT, label="Vale (novembro)"),
        plt.Line2D([0], [0], color=AMBER, marker="o", lw=2.0, label="Ticket médio"),
    ]
    ax1.legend(handles=legend_handles, loc="upper center", bbox_to_anchor=(0.5, -0.11), ncol=5, frameon=False, fontsize=8.4)
    fig.subplots_adjust(left=0.09, right=0.91, top=0.84, bottom=0.16)
    plt.savefig(os.path.join(ASSETS_DIR, "01_receita_ticket_mensal.png"), dpi=220)
    plt.close()

    # --- Gráfico 2: Canais — Receita Acumulada vs Churn ---
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(10.5, 4.5), dpi=220, sharey=True)
    c_plot = canal_df.sort_values("receita_liquida", ascending=True).reset_index(drop=True)
    color_map = {
        "Orgânico/SEO": GREEN_MAIN,
        "Indicação": GREEN_DARK,
        "Instagram Ads": RED_ALERT,
        "Google Ads": "#DC2626",
        "Não informado": SLATE_LIGHT,
    }
    colors = [color_map[c] for c in c_plot["canal_aquisicao"]]

    bL = axL.barh(c_plot["canal_aquisicao"], c_plot["receita_liquida"] / 1000.0, color=colors, height=0.58, zorder=3)
    axL.set_xlim(0, 980)
    axL.set_xticks([0, 200, 400, 600, 800])
    axL.xaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"R$ {int(x)}k"))
    axL.set_xlabel("Receita Líquida Acumulada (R$ mil)", fontsize=9.4, fontweight="bold", color="#1E293B")
    axL.set_title("Receita líquida por canal (2025)", fontsize=10.3, fontweight="bold", color="#0F172A", loc="left", pad=8)
    axL.grid(axis="x", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=0)
    for b, row in zip(bL, c_plot.itertuples()):
        axL.text(b.get_width() + 14, b.get_y() + b.get_height() / 2,
                 f"R$ {br_num(row.receita_liquida/1000, 1)}k ({row.clientes} cli.)", va="center", fontsize=8.0, color="#1E293B")

    bR = axR.barh(c_plot["canal_aquisicao"], c_plot["churn_pct"], color=colors, height=0.58, zorder=3)
    axR.axvline(25.0, color="#0F172A", linestyle="--", linewidth=1.1, zorder=2)
    axR.text(25.6, 4.44, "Média geral: 25,0%", fontsize=7.6, color="#0F172A", fontweight="bold")
    axR.set_xlim(0, 48)
    axR.set_xticks([0, 10, 20, 30, 40])
    axR.xaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"{int(x)}%"))
    axR.set_xlabel("Taxa de Churn Anual (%)", fontsize=9.4, fontweight="bold", color="#1E293B")
    axR.set_title("Taxa de cancelamento por canal", fontsize=10.3, fontweight="bold", color="#0F172A", loc="left", pad=8)
    axR.grid(axis="x", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=0)
    for b, row in zip(bR, c_plot.itertuples()):
        axR.text(b.get_width() + 0.9, b.get_y() + b.get_height() / 2,
                 f"{br_num(row.churn_pct, 1)}% ({row.cancelamentos})", va="center", fontsize=8.0,
                 color="#1E293B", fontweight="bold",
                 bbox=dict(boxstyle="square,pad=0.1", facecolor="white", edgecolor="none", alpha=0.85))

    fig.suptitle("Aquisição Orgânica e Indicação Dominam Receita com Metade do Churn da Mídia Paga",
                 fontsize=12.1, fontweight="bold", color="#0F172A", x=0.045, ha="left", y=0.955)
    fig.text(0.045, 0.895,
             "Base de 2.500 clientes  |  Instagram Ads e Google Ads concentram 67,4% dos cancelamentos (421 de 625)  |  Nulos preservados como 'Não informado'",
             fontsize=8.5, color="#475569")
    fig.subplots_adjust(left=0.145, right=0.97, top=0.80, bottom=0.14, wspace=0.14)
    plt.savefig(os.path.join(ASSETS_DIR, "02_canais_receita_churn.png"), dpi=220)
    plt.close()

    # --- Gráfico 3: Planos (Ticket vs Churn) e Estados (Churn) ---
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(10.5, 4.6), dpi=220)
    x = np.arange(len(plano_df))
    p_bars = axL.bar(x, plano_df["churn_pct"], width=0.50, color=[RED_ALERT, AMBER, GREEN_MAIN], zorder=3)
    axL.axhline(25.0, color="#334155", linestyle="--", linewidth=1.0, zorder=2)
    axL.text(2.38, 25.6, "Média\n25,0%", ha="right", va="bottom", fontsize=7.0, color="#334155", fontweight="bold")
    axL.set_xticks(x)
    axL.set_xticklabels([f"{r.plano}\n({r.clientes} cli.)" for r in plano_df.itertuples()], fontsize=9)
    axL.set_ylim(0, 42)
    axL.set_ylabel("Taxa de Churn (%)", fontsize=9.4, fontweight="bold", color="#1E293B")
    axL.set_title("Churn e ticket médio por plano", fontsize=10.3, fontweight="bold", color="#0F172A", loc="left", pad=8)
    axL.yaxis.set_major_formatter(mtick.FuncFormatter(lambda y, _: f"{int(y)}%"))
    axL.grid(axis="y", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=0)
    for b, row in zip(p_bars, plano_df.itertuples()):
        lbl = f"{br_num(row.churn_pct, 1)}%\nTM: R$ {br_num(row.ticket_medio, 2)}"
        axL.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.2, lbl,
                 ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#1E293B",
                 bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.92), zorder=5)

    uf_plot = uf_df.sort_values("churn_pct", ascending=True).reset_index(drop=True)
    u_colors = [
        RED_ALERT if u == "RJ" else (GREEN_MAIN if u == "SP" else ("#B45309" if v >= 29.0 else "#64748B"))
        for u, v in zip(uf_plot["estado"], uf_plot["churn_pct"])
    ]
    ub = axR.barh(uf_plot["estado"], uf_plot["churn_pct"], color=u_colors, height=0.62, zorder=3)
    axR.axvline(25.0, color="#0F172A", linestyle="--", linewidth=1.0, zorder=2)
    axR.set_xlim(0, 41)
    axR.set_xticks([0, 10, 20, 30, 40])
    axR.xaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"{int(x)}%"))
    axR.set_xlabel("Taxa de Churn (%)", fontsize=9.4, fontweight="bold", color="#1E293B")
    axR.set_title("Taxa de churn por estado (UF)", fontsize=10.3, fontweight="bold", color="#0F172A", loc="left", pad=8)
    axR.grid(axis="x", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=0)
    for b, row in zip(ub, uf_plot.itertuples()):
        axR.text(b.get_width() + 0.6, b.get_y() + b.get_height() / 2,
                 f"{br_num(row.churn_pct, 1)}% (n={row.clientes})", va="center", fontsize=7.6,
                 fontweight="bold" if row.estado in ("RJ", "SP") else "normal", color="#1E293B",
                 bbox=dict(boxstyle="square,pad=0.1", facecolor="white", edgecolor="none", alpha=0.92), zorder=5)

    fig.suptitle("Plano Básico Concentra Maior Evasão; RJ Lidera Churn Entre os Grandes Estados",
                 fontsize=12.1, fontweight="bold", color="#0F172A", x=0.045, ha="left", y=0.955)
    fig.text(0.045, 0.895,
             "SP, RJ e MG representam 68,0% da base (1.700 clientes)  |  RJ registra churn de 29,4% vs 23,1% em SP (+6,3 p.p.)",
             fontsize=8.5, color="#475569")
    fig.subplots_adjust(left=0.075, right=0.97, top=0.80, bottom=0.14, wspace=0.22)
    plt.savefig(os.path.join(ASSETS_DIR, "03_planos_estados_churn.png"), dpi=220)
    plt.close()

    # --- Gráfico 4: Motivos de Cancelamento e Distribuição de Tempo Ativo ---
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(10.5, 4.6), dpi=220)
    m_plot = motivos_df.sort_values("qtd", ascending=True).reset_index(drop=True)
    m_colors = [
        SLATE_LIGHT if m == "Não informado" else (RED_ALERT if m == "Preço / custo-benefício" else (AMBER if m == "Problemas na entrega" else GREEN_DARK))
        for m in m_plot["motivo_informado"]
    ]
    mb = axL.barh(m_plot["motivo_informado"], m_plot["qtd"], color=m_colors, height=0.58, zorder=3)
    axL.set_xlim(0, 265)
    axL.set_xlabel("Quantidade de cancelamentos", fontsize=9.4, fontweight="bold", color="#1E293B")
    axL.set_title("Motivos declarados de cancelamento (n = 625)", fontsize=10.1, fontweight="bold", color="#0F172A", loc="left", pad=8)
    axL.grid(axis="x", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=0)
    for b, row in zip(mb, m_plot.itertuples()):
        axL.text(b.get_width() + 4.0, b.get_y() + b.get_height() / 2,
                 f"{row.qtd} ({br_num(row.pct, 1)}%)", va="center", fontsize=8.1, fontweight="bold", color="#1E293B")

    axR.hist(tenure_s.values, bins=22, color=GREEN_MAIN, alpha=0.84, edgecolor="white", linewidth=0.6, zorder=3)
    ymax = axR.get_ylim()[1]
    axR.set_ylim(0, ymax * 1.12)
    axR.axvspan(0, 90, color="#FEE2E2", alpha=0.40, zorder=1)
    axR.axvline(84, color=RED_ALERT, linestyle="--", linewidth=2.0, zorder=5, label="Mediana: 84 dias (~2,8 meses)")
    axR.axvline(118, color=AMBER, linestyle="-", linewidth=2.0, zorder=5, label="Média: 118 dias (~3,9 meses)")
    axR.text(44, ymax * 1.07, "1º Trimestre\ncrítico", ha="center", va="top", fontsize=7.6, color=RED_ALERT, fontweight="bold")
    axR.set_xlabel("Tempo ativo antes do cancelamento (dias)", fontsize=9.4, fontweight="bold", color="#1E293B")
    axR.set_ylabel("Clientes cancelados", fontsize=9.4, fontweight="bold", color="#1E293B")
    axR.set_title("Tempo ativo até o cancelamento", fontsize=10.1, fontweight="bold", color="#0F172A", loc="left", pad=8)
    axR.grid(axis="y", color="#E2E8F0", linestyle="--", linewidth=0.7, zorder=0)
    axR.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.0)

    rj_pct = br_num(rj_entrega_n / rj_tot_can * 100, 1)
    non_rj_pct = br_num(nao_rj_entrega_n / nao_rj_tot_can * 100, 1)
    fig.suptitle("Preço e Acúmulo Lideram Motivos; Metade dos Cancelamentos Ocorre em Até 84 Dias",
                 fontsize=12.1, fontweight="bold", color="#0F172A", x=0.045, ha="left", y=0.955)
    fig.text(0.045, 0.895,
             f"No RJ, problemas de entrega somam {rj_pct}% dos cancelamentos ({rj_entrega_n}/{rj_tot_can}), vs {non_rj_pct}% nas demais UFs ({nao_rj_entrega_n}/{nao_rj_tot_can})",
             fontsize=8.5, color="#475569")
    fig.subplots_adjust(left=0.255, right=0.97, top=0.80, bottom=0.14, wspace=0.26)
    plt.savefig(os.path.join(ASSETS_DIR, "04_motivos_tempo_cancelamento.png"), dpi=220)
    plt.close()
    print("\nGráficos gerados em:", ASSETS_DIR)


if __name__ == "__main__":
    run_pipeline()
