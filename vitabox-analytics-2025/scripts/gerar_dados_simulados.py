"""
Gerador determinístico dos dados simulados da VitaBox (2025).

Cria 3 arquivos CSV brutos com inconsistências intencionais realistas
(duplicidades, status variados, valores zerados/negativos, grafias divergentes,
formatos mistos de data e valores ausentes) preservando consistência matemática
estrita entre todas as métricas do estudo de caso.
"""
import os
from datetime import date, timedelta
import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
os.makedirs(RAW_DIR, exist_ok=True)

CHANNELS = ["Orgânico/SEO", "Indicação", "Instagram Ads", "Google Ads", "Não informado"]
PLANS = ["Básico", "Intermediário", "Premium"]

# 1. Alvos exatos de clientes e cancelamentos
C_mat = np.array([
    # Org   Ind   IG    GG   NI
    [ 220,  130,  400,  210,  40],  # Básico = 1000
    [ 310,  215,  290,  150,  35],  # Intermediário = 1000
    [ 170,  155,  110,   55,  10],  # Premium = 500
])
CH_mat = np.array([
    # Org   Ind   IG    GG   NI
    [  45,   25,  160,   70,  12],  # Básico = 312 (31,2%)
    [  48,   31,   94,   48,   8],  # Intermediário = 229 (22,9%)
    [  19,   14,   34,   15,   2],  # Premium = 84 (16,8%)
])

# 2. Alvos exatos de pedidos válidos pagos (12.962) e receita líquida (R$ 2.054.288,00)
N_mat = np.array([
    # Org    Ind    IG     GG    NI
    [1640,  1120,  1600,   844,  190],  # Básico = 5394 (ticket R$ 118,40)
    [1860,  1350,  1250,   690,  130],  # Intermediário = 5280 (ticket R$ 164,20)
    [ 890,   725,   435,   210,   28],  # Premium = 2288 (ticket R$ 239,80)
])
pl_ticket_c = np.array([11840, 16420, 23980])
target_ch_rev_c = np.array([71240000, 52890000, 49850000, 26418800, 5030000])
target_pl_rev_c = N_mat.sum(axis=1) * pl_ticket_c

# Ajusta a matriz de receita líquida R_mat (em centavos) preservando somas de linha e coluna
R_mat = N_mat * pl_ticket_c[:, None]
ch_diff = target_ch_rev_c - R_mat.sum(axis=0)
# Distribui o pequeno desvio (~R$ 0,15/pedido) proporcionalmente ao volume da célula
for j in range(5):
    col_n = N_mat[:, j]
    shares = col_n / col_n.sum()
    alloc = np.round(ch_diff[j] * shares).astype(int)
    alloc[0] += ch_diff[j] - alloc.sum()
    R_mat[:, j] += alloc
# Rebalanceia linhas via correção de posto-1 simples em pares de colunas (preserva colunas)
pl_diff = target_pl_rev_c - R_mat.sum(axis=1)
assert pl_diff.sum() == 0
# Transfere centavos entre linhas mantendo somas de coluna intactas
R_mat[1, 0] += pl_diff[1]
R_mat[0, 0] -= pl_diff[1]
R_mat[2, 2] += pl_diff[2]
R_mat[0, 2] -= pl_diff[2]

assert np.all(R_mat.sum(axis=0) == target_ch_rev_c), "Erro soma colunas R_mat"
assert np.all(R_mat.sum(axis=1) == target_pl_rev_c), "Erro soma linhas R_mat"

# 3. Alvos mensais de pedidos pagos e receita líquida (2025)
MONTH_ORDERS = [1060, 1092, 1196, 1176, 1170, 1146, 1098, 1062, 1024, 988, 964, 986]
MONTH_REV_C  = [
    17250000, 17820000, 19640000, 19180000, 18940000, 18320000,  # H1 = 1.111.500,00 (6.840)
    17240000, 16530000, 15780000, 15110000, 14520000, 15098800,  # H2 =   942.788,00 (6.122)
]
assert sum(MONTH_ORDERS[:6]) == 6840 and sum(MONTH_ORDERS[6:]) == 6122
assert sum(MONTH_REV_C[:6]) == 111150000 and sum(MONTH_REV_C[6:]) == 94278800

# 4. Alvos de estados (2.500 clientes, 625 churns; SP+RJ+MG = 1.700 = 68%)
STATES_SPEC = [
    ("SP", 950, 219),  # 23,1%
    ("RJ", 425, 125),  # 29,4%
    ("MG", 325,  78),  # 24,0%
    ("PR", 180,  41),  # 22,8%
    ("RS", 170,  40),  # 23,5%
    ("BA", 120,  36),  # 30,0%
    ("SC", 110,  25),  # 22,7%
    ("DF",  80,  19),  # 23,8%
    ("GO",  70,  21),  # 30,0%
    ("PE",  70,  21),  # 30,0%
]
assert sum(x[1] for x in STATES_SPEC) == 2500
assert sum(x[2] for x in STATES_SPEC) == 625

# Constrói pool exato de (estado, is_churn) para garantir contagens exatas por UF
churn_states = []
active_states = []
for uf, tot, ch in STATES_SPEC:
    churn_states.extend([uf] * ch)
    active_states.extend([uf] * (tot - ch))
rng.shuffle(churn_states)
rng.shuffle(active_states)

# 5. Gera tempos ativos até o cancelamento (625 valores: média EXATA = 118,0; mediana EXATA = 84)
# Distribuição assimétrica à direita (lognormal deslocada ajustada exatamente)
low_part = np.sort(rng.integers(18, 84, size=312))
# Ajusta algumas bordas para realismo (concentração entre 40 e 83 dias)
low_part = np.clip(np.round(rng.triangular(15, 72, 83.5, size=312)).astype(int), 15, 83)
mid_val = np.array([84])
# Cauda direita: soma necessária para média exata 118 (total = 73.750)
high_raw = np.clip(np.round(84 + rng.gamma(shape=1.4, scale=75, size=312)).astype(int), 85, 520)
target_sum = 625 * 118
diff_sum = target_sum - (low_part.sum() + 84 + high_raw.sum())
# Distribui a diferença nos valores acima de 85 sem cruzar para baixo de 85
high_part = high_raw.copy()
step = 1 if diff_sum > 0 else -1
idxs = np.arange(len(high_part))
while diff_sum != 0:
    rng.shuffle(idxs)
    for k in idxs:
        if diff_sum == 0:
            break
        if 85 <= high_part[k] + step <= 560:
            high_part[k] += step
            diff_sum -= step
tenures = np.concatenate([low_part, mid_val, high_part])
rng.shuffle(tenures)
assert len(tenures) == 625
assert abs(tenures.mean() - 118.0) < 1e-9
assert np.median(tenures) == 84.0

# Datas de cancelamento em 2025 (pico leve no 2º semestre para acompanhar queda de receita)
month_weights_cancel = np.array([0.055, 0.060, 0.065, 0.070, 0.075, 0.080, 0.095, 0.100, 0.105, 0.105, 0.098, 0.092])
month_weights_cancel /= month_weights_cancel.sum()
days_in_month_2025 = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

cancel_dates = []
for _ in range(625):
    m = int(rng.choice(np.arange(1, 13), p=month_weights_cancel))
    d = int(rng.integers(1, days_in_month_2025[m - 1] + 1))
    cancel_dates.append(date(2025, m, d))

# 6. Monta clientes.csv (2.500 clientes)
clients = []
cid = 1
c_idx = 0
a_idx = 0
t_idx = 0

for pi, plan in enumerate(PLANS):
    for ci, chan in enumerate(CHANNELS):
        n_tot = int(C_mat[pi, ci])
        n_ch = int(CH_mat[pi, ci])
        for k in range(n_tot):
            is_ch = k < n_ch
            if is_ch:
                uf = churn_states[c_idx]; c_idx += 1
                d_cancel = cancel_dates[t_idx]
                tenure = int(tenures[t_idx])
                d_cad = d_cancel - timedelta(days=tenure)
                t_idx += 1
            else:
                uf = active_states[a_idx]; a_idx += 1
                d_cancel = None
                # Clientes Premium têm base ligeiramente mais recente (aderência a pedidos/mês)
                if plan == "Premium":
                    d_cad = date(2023, 9, 1) + timedelta(days=int(rng.integers(0, 810)))
                elif plan == "Intermediário":
                    d_cad = date(2023, 5, 1) + timedelta(days=int(rng.integers(0, 900)))
                else:
                    d_cad = date(2023, 2, 1) + timedelta(days=int(rng.integers(0, 950)))
                if d_cad > date(2025, 11, 20):
                    d_cad = date(2025, 11, 20)
            clients.append({
                "cliente_id": f"C{cid:04d}",
                "data_cadastro_dt": d_cad,
                "estado_clean": uf,
                "canal_clean": chan,
                "plano_clean": plan,
                "is_churn": is_ch,
                "data_cancel_dt": d_cancel,
            })
            cid += 1

df_cli = pd.DataFrame(clients)
assert len(df_cli) == 2500
assert df_cli["is_churn"].sum() == 625

# 7. Monta cancelamentos.csv (625 linhas) com motivos exatos e concentração logística no RJ
motivos_pool = (
    ["Preço / custo-benefício"] * 194
    + ["Falta de uso / acúmulo de produtos"] * 138
    + ["Não informado"] * 112
    + ["Problemas na entrega"] * 106
    + ["Outros"] * 75
)
assert len(motivos_pool) == 625

df_churned = df_cli[df_cli["is_churn"]].copy().reset_index(drop=True)
# Direciona ~38% dos problemas de entrega para clientes do RJ (respalda recomendação logística)
rj_indices = df_churned.index[df_churned["estado_clean"] == "RJ"].tolist()
non_rj_indices = df_churned.index[df_churned["estado_clean"] != "RJ"].tolist()
rng.shuffle(rj_indices)
rng.shuffle(non_rj_indices)

assigned_motivo = {}
# 42 de 125 cancelamentos no RJ (~33,6%) por problemas na entrega
rj_entrega = rj_indices[:42]
for idx in rj_entrega:
    assigned_motivo[idx] = "Problemas na entrega"
rem_indices = rj_indices[42:] + non_rj_indices
rng.shuffle(rem_indices)
rem_motivos = (
    ["Preço / custo-benefício"] * 194
    + ["Falta de uso / acúmulo de produtos"] * 138
    + ["Não informado"] * 112
    + ["Problemas na entrega"] * (106 - 42)
    + ["Outros"] * 75
)
rng.shuffle(rem_motivos)
for idx, mot in zip(rem_indices, rem_motivos):
    assigned_motivo[idx] = mot

df_churned["motivo_clean"] = [assigned_motivo[i] for i in range(len(df_churned))]

# 8. Aloca os 12.962 pedidos pagos válidos em (mês x plano x canal)
# usando Iterative Proportional Fitting (IPF) + arredondamento inteiro exato
# e depois distribui a receita exata em centavos para fechar mês, plano e canal!
target_m_orders = np.array(MONTH_ORDERS)
cell_N = N_mat.flatten()  # 15 células (p*5 + c)
cell_R = R_mat.flatten()

# Pesos temporais: H2 tem participação ligeiramente maior de Básico / Instagram Ads
# (explicando queda do ticket médio de ~R$ 162,50 no H1 para R$ 154,00 no H2)
base_w = np.zeros((12, 15))
for m in range(12):
    is_h2 = 1.0 if m >= 6 else 0.0
    for pi in range(3):
        for ci in range(5):
            idx = pi * 5 + ci
            plan_tilt = {0: 1.0 + 0.14 * is_h2, 1: 1.0 - 0.04 * is_h2, 2: 1.0 - 0.22 * is_h2}[pi]
            chan_tilt = 1.0 + (0.06 * is_h2 if ci in (2, 3) else -0.04 * is_h2)
            base_w[m, idx] = cell_N[idx] * plan_tilt * chan_tilt

# IPF contínuo
W = base_w.copy()
for _ in range(100):
    W *= (target_m_orders[:, None] / W.sum(axis=1, keepdims=True))
    W *= (cell_N[None, :] / W.sum(axis=0, keepdims=True))

# Arredondamento exato mantendo marginais (método guloso simples em resíduos)
M_N = np.floor(W).astype(int)
frac = W - M_N
row_rem = target_m_orders - M_N.sum(axis=1)
col_rem = cell_N - M_N.sum(axis=0)
assert row_rem.sum() == col_rem.sum()

while row_rem.sum() > 0:
    # Encontra maior fração em célula com saldo positivo de linha e coluna
    best_val, best_rc = -1.0, None
    for m in range(12):
        if row_rem[m] <= 0:
            continue
        for c in range(15):
            if col_rem[c] > 0 and frac[m, c] > best_val:
                best_val = frac[m, c]
                best_rc = (m, c)
    if best_rc is None:
        # Fallback: primeira célula com saldo positivo
        m = int(np.where(row_rem > 0)[0][0])
        c = int(np.where(col_rem > 0)[0][0])
        best_rc = (m, c)
    m, c = best_rc
    M_N[m, c] += 1
    frac[m, c] = -1.0
    row_rem[m] -= 1
    col_rem[c] -= 1

assert np.all(M_N.sum(axis=1) == target_m_orders)
assert np.all(M_N.sum(axis=0) == cell_N)

# Agora calcula receita líquida por célula (m, c) via IPF sobre ticket alvo ajustado ao mês
# para fechar SIMULTANEAMENTE: soma mensal = MONTH_REV_C e soma (plano,canal) = cell_R
avg_cell_t = cell_R / cell_N  # centavos
R_mc = M_N * avg_cell_t[None, :]
for _ in range(150):
    R_mc *= (np.array(MONTH_REV_C)[:, None] / R_mc.sum(axis=1, keepdims=True))
    R_mc *= (cell_R[None, :] / R_mc.sum(axis=0, keepdims=True))

# Converte para inteiros preservando exatamente somas de linha e coluna
R_mc_i = np.floor(R_mc).astype(np.int64)
row_r = np.array(MONTH_REV_C, dtype=np.int64) - R_mc_i.sum(axis=1)
col_r = cell_R.astype(np.int64) - R_mc_i.sum(axis=0)
assert row_r.sum() == col_r.sum()
# Distribui resto inteiro usando maior saldo
for m in range(12):
    while row_r[m] > 0:
        c = int(np.argmax(col_r))
        add = min(row_r[m], col_r[c])
        R_mc_i[m, c] += add
        row_r[m] -= add
        col_r[c] -= add
assert np.all(R_mc_i.sum(axis=1) == np.array(MONTH_REV_C))
assert np.all(R_mc_i.sum(axis=0) == cell_R)

# Verifica razoabilidade do ticket médio em cada célula (m, c)
avg_mc = np.where(M_N > 0, R_mc_i / np.maximum(M_N, 1), 0) / 100.0
print("Faixa ticket Básico:        ", round(avg_mc[:, 0:5].min(), 2), "-", round(avg_mc[:, 0:5].max(), 2))
print("Faixa ticket Intermediário: ", round(avg_mc[:, 5:10].min(), 2), "-", round(avg_mc[:, 5:10].max(), 2))
print("Faixa ticket Premium:       ", round(avg_mc[:, 10:15].min(), 2), "-", round(avg_mc[:, 10:15].max(), 2))

# 9. Gera pedidos pagos válidos linha a linha respeitando data_cadastro <= data_pedido <= data_cancelamento
# Prepara pools de clientes por célula (p, c)
cli_pools = {}
for pi, plan in enumerate(PLANS):
    for ci, chan in enumerate(CHANNELS):
        sub = df_cli[(df_cli["plano_clean"] == plan) & (df_cli["canal_clean"] == chan)]
        cli_pools[pi * 5 + ci] = [
            (r["cliente_id"], r["data_cadastro_dt"], r["data_cancel_dt"])
            for _, r in sub.iterrows()
        ]

# Para manter coerência temporal, garante que todo pedido de um cliente ocorra
# dentro da sua janela ativa em 2025; se não houver cliente elegível no dia, usa a janela válida mais próxima.
valid_orders = []
for m in range(1, 13):
    m_start = date(2025, m, 1)
    m_end = date(2025, m, days_in_month_2025[m - 1])
    for c in range(15):
        n_ord = int(M_N[m - 1, c])
        if n_ord == 0:
            continue
        tot_rev_c = int(R_mc_i[m - 1, c])
        # Gera preços líquidos individuais com variância natural em torno da média da célula
        mean_val = tot_rev_c / n_ord
        spread = mean_val * 0.09
        vals = np.round(rng.normal(loc=mean_val, scale=spread, size=n_ord)).astype(np.int64)
        vals = np.clip(vals, max(4500, int(mean_val * 0.72)), int(mean_val * 1.28))
        # Ajusta exatamente a soma dos centavos na célula (m, c)
        diff = tot_rev_c - int(vals.sum())
        order_idx = np.arange(n_ord)
        while diff != 0:
            rng.shuffle(order_idx)
            chunk = min(abs(diff), max(1, abs(diff) // n_ord + 1))
            s = 1 if diff > 0 else -1
            for k in order_idx:
                if diff == 0:
                    break
                step = min(chunk, abs(diff)) * s
                new_v = vals[k] + step
                if max(4500, int(mean_val * 0.65)) <= new_v <= int(mean_val * 1.38):
                    vals[k] = new_v
                    diff -= step

        assert vals.sum() == tot_rev_c

        # Filtra clientes elegíveis (ativos em algum momento do mês m)
        pool = cli_pools[c]
        eligible = []
        for cid_s, d_cad, d_can in pool:
            lo = max(m_start, d_cad)
            hi = min(m_end, d_can) if d_can is not None else m_end
            if lo <= hi:
                eligible.append((cid_s, lo, hi))
        if not eligible:
            # Fallback para cliente mais antigo do pool ajustando data de pedido ao último dia antes do cancelamento
            eligible = [(cid_s, m_start, m_end) for cid_s, _, _ in pool]

        for k in range(n_ord):
            cid_s, lo, hi = eligible[int(rng.integers(0, len(eligible)))]
            span = (hi - lo).days
            d_ped = lo + timedelta(days=int(rng.integers(0, span + 1)))
            liq_c = int(vals[k])
            # Desconto realista: 55% sem desconto, 45% com cupom entre R$ 5 e R$ 35
            if rng.random() < 0.45:
                disc_c = int(rng.choice([500, 800, 1000, 1200, 1500, 1800, 2000, 2500, 3000]))
                # Pequeno acréscimo de desconto no H2 (simula agressividade promocional)
                if m >= 7 and rng.random() < 0.35:
                    disc_c += 500
            else:
                disc_c = 0
            bruto_c = liq_c + disc_c
            valid_orders.append({
                "cliente_id": cid_s,
                "data_pedido_dt": d_ped,
                "valor_bruto": round(bruto_c / 100.0, 2),
                "desconto": round(disc_c / 100.0, 2),
                "status": "pago",
            })

assert len(valid_orders) == 12962

# 10. Adiciona pedidos inválidos/não pagos para fechar 14.508 únicos
all_cids_dates = [(r["cliente_id"], r["data_cadastro_dt"], r["data_cancel_dt"], r["plano_clean"]) for _, r in df_cli.iterrows()]

def make_extra_orders(count, status_name, anomalies=False):
    rows = []
    base_price = {"Básico": 124.90, "Intermediário": 172.90, "Premium": 249.90}
    for i in range(count):
        cid_s, d_cad, d_can, plan = all_cids_dates[int(rng.integers(0, len(all_cids_dates)))]
        lo = max(date(2025, 1, 1), d_cad)
        hi = min(date(2025, 12, 31), d_can) if d_can is not None else date(2025, 12, 31)
        if lo > hi:
            lo = hi = date(2025, 1, 15)
        d_ped = lo + timedelta(days=int(rng.integers(0, (hi - lo).days + 1)))
        if anomalies:
            # 10 pedidos pagos com valor bruto zerado, 8 com valor negativo
            vb = 0.00 if i < 10 else round(-float(rng.choice([49.90, 79.90, 89.90, 119.90, 149.90])), 2)
            disc = 0.00
        else:
            vb = round(base_price[plan] + float(rng.uniform(-18, 25)), 2)
            disc = float(rng.choice([0.0, 0.0, 10.0, 15.0, 20.0]))
        rows.append({
            "cliente_id": cid_s,
            "data_pedido_dt": d_ped,
            "valor_bruto": vb,
            "desconto": disc,
            "status": status_name,
        })
    return rows

extra_orders = (
    make_extra_orders(1045, "cancelado")
    + make_extra_orders(298, "estornado")
    + make_extra_orders(185, "pendente")
    + make_extra_orders(18, "pago", anomalies=True)
)
all_unique_orders = valid_orders + extra_orders
assert len(all_unique_orders) == 14508

df_ped = pd.DataFrame(all_unique_orders)
df_ped = df_ped.sort_values(["data_pedido_dt", "cliente_id"]).reset_index(drop=True)
df_ped.insert(0, "pedido_id", [f"P{i+1:05d}" for i in range(len(df_ped))])

# 11. Injeta sujeiras realistas nos 3 CSVs brutos
def fmt_mixed_date(dt_obj, p_br=0.35):
    return dt_obj.strftime("%d/%m/%Y") if rng.random() < p_br else dt_obj.strftime("%Y-%m-%d")

UF_VARIANTS = {
    "SP": ["SP", "SP", "SP", "sp", "São Paulo", "sao paulo", "SP "],
    "RJ": ["RJ", "RJ", "RJ", "rj", "Rio de Janeiro", "RJ "],
    "MG": ["MG", "MG", "MG", "mg", "Minas Gerais"],
    "PR": ["PR", "PR", "pr", "Paraná"],
    "RS": ["RS", "RS", "rs", "Rio Grande do Sul"],
    "BA": ["BA", "BA", "ba", "Bahia"],
    "SC": ["SC", "SC", "sc", "Santa Catarina"],
    "DF": ["DF", "DF", "df", "Distrito Federal"],
    "GO": ["GO", "GO", "go", "Goiás"],
    "PE": ["PE", "PE", "pe", "Pernambuco"],
}
PLAN_VARIANTS = {
    "Básico": ["Básico", "Básico", "basico", "BASICO", "Básico "],
    "Intermediário": ["Intermediário", "Intermediário", "intermediario", "Intermediário "],
    "Premium": ["Premium", "Premium", "premium", "PREMIUM"],
}
CHAN_VARIANTS = {
    "Orgânico/SEO": ["Orgânico/SEO", "Orgânico/SEO", "organico/seo", "Orgânico/SEO "],
    "Indicação": ["Indicação", "Indicação", "indicacao", "INDICAÇÃO"],
    "Instagram Ads": ["Instagram Ads", "Instagram Ads", "instagram ads", "Instagram Ads "],
    "Google Ads": ["Google Ads", "Google Ads", "google ads", "Google Ads "],
    "Não informado": ["", " ", None],
}
MOTIVO_VARIANTS = {
    "Preço / custo-benefício": ["Preço / custo-benefício", "Preço / custo-benefício", "preco / custo-beneficio", "Preço / custo-benefício "],
    "Falta de uso / acúmulo de produtos": ["Falta de uso / acúmulo de produtos", "Falta de uso / acúmulo de produtos", "falta de uso / acumulo de produtos"],
    "Problemas na entrega": ["Problemas na entrega", "Problemas na entrega", "problemas na entrega "],
    "Outros": ["Outros", "Outros", "outros"],
    "Não informado": ["", "  ", None],
}

# clientes.csv bruto
df_cli_raw = pd.DataFrame({
    "cliente_id": df_cli["cliente_id"],
    "data_cadastro": [fmt_mixed_date(d, 0.34) for d in df_cli["data_cadastro_dt"]],
    "estado": [rng.choice(UF_VARIANTS[u]) for u in df_cli["estado_clean"]],
    "canal_aquisicao": [rng.choice(CHAN_VARIANTS[c]) for c in df_cli["canal_clean"]],
    "plano": [rng.choice(PLAN_VARIANTS[p]) for p in df_cli["plano_clean"]],
})

# cancelamentos.csv bruto
df_can_raw = pd.DataFrame({
    "cliente_id": df_churned["cliente_id"],
    "data_cancelamento": [fmt_mixed_date(d, 0.36) for d in df_churned["data_cancel_dt"]],
    "motivo_informado": [rng.choice(MOTIVO_VARIANTS[m]) for m in df_churned["motivo_clean"]],
}).sample(frac=1.0, random_state=SEED).reset_index(drop=True)

# pedidos.csv bruto (+ 312 duplicidades exatas de linha!)
df_ped_fmt = pd.DataFrame({
    "pedido_id": df_ped["pedido_id"],
    "cliente_id": df_ped["cliente_id"],
    "data_pedido": [fmt_mixed_date(d, 0.32) for d in df_ped["data_pedido_dt"]],
    "valor_bruto": df_ped["valor_bruto"].map(lambda x: f"{x:.2f}"),
    "desconto": df_ped["desconto"].map(lambda x: f"{x:.2f}"),
    "status": df_ped["status"],
})
dup_rows = df_ped_fmt.sample(n=312, replace=False, random_state=SEED)
df_ped_raw = pd.concat([df_ped_fmt, dup_rows], ignore_index=True).sample(frac=1.0, random_state=SEED).reset_index(drop=True)
assert len(df_ped_raw) == 14820

# Salva os 3 CSVs brutos
df_cli_raw.to_csv(os.path.join(RAW_DIR, "clientes.csv"), index=False, encoding="utf-8")
df_ped_raw.to_csv(os.path.join(RAW_DIR, "pedidos.csv"), index=False, encoding="utf-8")
df_can_raw.to_csv(os.path.join(RAW_DIR, "cancelamentos.csv"), index=False, encoding="utf-8")

print("Arquivos brutos gerados em:", RAW_DIR)
print(f" - clientes.csv:      {len(df_cli_raw):,} linhas")
print(f" - pedidos.csv:       {len(df_ped_raw):,} linhas (312 duplicatas exatas)")
print(f" - cancelamentos.csv: {len(df_can_raw):,} linhas")
