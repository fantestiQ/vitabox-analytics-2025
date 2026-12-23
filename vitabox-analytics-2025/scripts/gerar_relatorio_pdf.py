"""
Gera o relatório executivo visual de 4 páginas (relatorio_vitabox_2025.pdf)
usando WeasyPrint a partir de resumo_metricas.json e dos 4 gráficos em assets/.
"""
import os
import json
from weasyprint import HTML

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
OUT_PDF = os.path.join(BASE_DIR, "relatorio_vitabox_2025.pdf")

with open(os.path.join(PROC_DIR, "resumo_metricas.json"), "r", encoding="utf-8") as f:
    sm = json.load(f)


def brl(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(v: float) -> str:
    return f"{v:,.1f}%".replace(",", "X").replace(".", ",").replace("X", ".")


def int_br(v: int) -> str:
    return f"{int(v):,}".replace(",", ".")


def img_uri(fname: str) -> str:
    return "file://" + os.path.abspath(os.path.join(ASSETS_DIR, fname))


canal_rows = ""
for r in sm["canais"]:
    badge = "badge-green" if r["churn_pct"] < 20 else ("badge-red" if r["churn_pct"] >= 30 else "badge-gray")
    canal_rows += f"""
    <tr>
      <td><strong>{r['canal_aquisicao']}</strong></td>
      <td class="num">{int_br(r['clientes'])}</td>
      <td class="num">{int_br(r['pedidos'])}</td>
      <td class="num">{brl(r['receita_liquida'])}</td>
      <td class="num">{brl(r['receita_por_cliente'])}</td>
      <td class="num"><span class="badge {badge}">{pct(r['churn_pct'])} ({r['cancelamentos']})</span></td>
    </tr>"""

plano_rows = ""
for r in sm["planos"]:
    badge = "badge-red" if r["churn_pct"] >= 30 else ("badge-amber" if r["churn_pct"] >= 20 else "badge-green")
    plano_rows += f"""
    <tr>
      <td><strong>{r['plano']}</strong></td>
      <td class="num">{int_br(r['clientes'])}</td>
      <td class="num">{int_br(r['pedidos'])}</td>
      <td class="num">{brl(r['ticket_medio'])}</td>
      <td class="num">{brl(r['receita_liquida'])}</td>
      <td class="num"><span class="badge {badge}">{pct(r['churn_pct'])} ({r['cancelamentos']})</span></td>
    </tr>"""

# Divide 10 estados em 2 tabelas de 5 linhas lado a lado (visual limpo e sem sobreposição)
ufs = sm["estados"]
uf_left, uf_right = ufs[:5], ufs[5:]

def make_uf_table(rows):
    body = ""
    for r in rows:
        hl = ' class="hl-rj"' if r["estado"] == "RJ" else ""
        body += f"""
        <tr{hl}>
          <td><strong>{r['estado']}</strong></td>
          <td class="num">{int_br(r['clientes'])} ({pct(r['share_clientes_pct'])})</td>
          <td class="num">{r['cancelamentos']}</td>
          <td class="num">{pct(r['churn_pct'])}</td>
        </tr>"""
    return f"""
    <table class="compact">
      <thead>
        <tr>
          <th>UF</th>
          <th class="num">Clientes (% base)</th>
          <th class="num">Canc.</th>
          <th class="num">Churn</th>
        </tr>
      </thead>
      <tbody>{body}</tbody>
    </table>"""

mot_rows = ""
for r in sm["motivos"]:
    mot_rows += f"""
    <tr>
      <td>{r['motivo_informado']}</td>
      <td class="num">{r['qtd']}</td>
      <td class="num">{pct(r['pct'])}</td>
    </tr>"""

rj_ent_pct = pct(sm["rj_entrega_n"] / sm["rj_tot_can"] * 100)
nrj_ent_pct = pct(sm["nao_rj_entrega_n"] / sm["nao_rj_tot_can"] * 100)

html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<style>
  @page {{
    size: A4 portrait;
    margin: 12mm 13mm 14mm 13mm;
    @bottom-left {{
      content: "VitaBox Analytics 2025  |  Diagnóstico de Receita e Retenção";
      font-family: "DejaVu Sans", sans-serif;
      font-size: 7.2pt;
      color: #64748B;
    }}
    @bottom-right {{
      content: "Página " counter(page) " de " counter(pages);
      font-family: "DejaVu Sans", sans-serif;
      font-size: 7.2pt;
      color: #64748B;
    }}
  }}
  @page :first {{
    margin: 0 0 14mm 0;
    @bottom-left {{ content: none; }}
    @bottom-right {{ content: none; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "DejaVu Sans", sans-serif;
    color: #0F172A;
    font-size: 8.3pt;
    line-height: 1.40;
    margin: 0;
    padding: 0;
  }}
  .page-break {{ page-break-before: always; }}
  .hero {{
    background: linear-gradient(135deg, #052E16 0%, #14532D 58%, #166534 100%);
    color: #FFFFFF;
    padding: 20mm 15mm 12mm 15mm;
  }}
  .hero .kicker {{
    font-size: 7.4pt;
    text-transform: uppercase;
    letter-spacing: 1.4px;
    color: #86EFAC;
    font-weight: bold;
    margin-bottom: 6px;
  }}
  .hero h1 {{
    font-size: 21pt;
    line-height: 1.18;
    margin: 0 0 8px 0;
    font-weight: bold;
  }}
  .hero .subtitle {{
    font-size: 9.5pt;
    color: #DCFCE7;
    margin: 0;
    line-height: 1.45;
  }}
  .cover-body {{
    padding: 9mm 15mm 0 15mm;
  }}
  .kpi-grid {{
    display: table;
    width: 100%;
    border-spacing: 6px 0;
    margin: 0 -6px 12px -6px;
    table-layout: fixed;
  }}
  .kpi-card {{
    display: table-cell;
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-top: 3px solid #15803D;
    border-radius: 5px;
    padding: 9px 9px;
    vertical-align: top;
  }}
  .kpi-card.alert {{ border-top-color: #B91C1C; }}
  .kpi-card.amber {{ border-top-color: #B45309; }}
  .kpi-label {{
    font-size: 6.7pt;
    color: #475569;
    text-transform: uppercase;
    letter-spacing: 0.35px;
    font-weight: bold;
  }}
  .kpi-val {{
    font-size: 11.4pt;
    font-weight: bold;
    color: #0F172A;
    margin: 4px 0 2px 0;
    white-space: nowrap;
  }}
  .kpi-sub {{
    font-size: 6.9pt;
    color: #64748B;
  }}
  h2 {{
    font-size: 11.5pt;
    color: #14532D;
    border-bottom: 1.5px solid #15803D;
    padding-bottom: 2.5px;
    margin: 8px 0 5px 0;
  }}
  h3 {{
    font-size: 9.0pt;
    color: #0F172A;
    margin: 10px 0 4px 0;
  }}
  p {{ margin: 2px 0 5px 0; }}
  .callout {{
    background: #F0FDF4;
    border-left: 3.5px solid #15803D;
    padding: 8px 11px;
    margin: 6px 0 10px 0;
    border-radius: 0 4px 4px 0;
    font-size: 8.1pt;
  }}
  .callout.warn {{
    background: #FEF2F2;
    border-left-color: #B91C1C;
    font-size: 7.9pt;
  }}
  .callout.info {{
    background: #F8FAFC;
    border-left-color: #475569;
    font-size: 7.9pt;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 4px 0 8px 0;
    font-size: 7.6pt;
  }}
  table.compact {{
    font-size: 7.5pt;
    margin: 3px 0 6px 0;
  }}
  th {{
    background: #1E293B;
    color: #FFFFFF;
    text-align: left;
    padding: 4.5px 6px;
    font-size: 7.2pt;
    font-weight: bold;
  }}
  td {{
    padding: 4px 6px;
    border-bottom: 1px solid #E2E8F0;
    vertical-align: middle;
  }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  tr.hl-rj td {{ background: #FEF2F2 !important; font-weight: bold; }}
  .num {{ text-align: right; white-space: nowrap; }}
  th.num {{ text-align: right; }}
  .badge {{
    display: inline-block;
    padding: 1px 5px;
    border-radius: 10px;
    font-size: 6.9pt;
    font-weight: bold;
    white-space: nowrap;
  }}
  .badge-green {{ background: #DCFCE7; color: #166534; }}
  .badge-red   {{ background: #FEE2E2; color: #991B1B; }}
  .badge-amber {{ background: #FEF3C7; color: #92400E; }}
  .badge-gray  {{ background: #E2E8F0; color: #334155; }}
  .chart-box {{
    margin: 5px 0 7px 0;
    border: 1px solid #E2E8F0;
    border-radius: 5px;
    padding: 5px;
    background: #FFFFFF;
    text-align: center;
  }}
  .chart-box img {{
    width: 100%;
    max-height: 76mm;
    object-fit: contain;
    display: block;
    margin: 0 auto;
  }}
  .two-col {{
    display: table;
    width: 100%;
    table-layout: fixed;
    border-spacing: 8px 0;
    margin: 0 -8px;
  }}
  .col {{
    display: table-cell;
    vertical-align: top;
    width: 50%;
  }}
  .action-card {{
    border: 1px solid #CBD5E1;
    border-left: 4px solid #15803D;
    border-radius: 4px;
    padding: 6.5px 10px;
    margin-bottom: 6px;
    background: #FFFFFF;
    font-size: 7.8pt;
    line-height: 1.36;
  }}
  .action-card .tag {{
    font-size: 6.7pt;
    font-weight: bold;
    text-transform: uppercase;
    color: #15803D;
    letter-spacing: 0.45px;
  }}
  .action-card .title {{
    font-size: 8.6pt;
    font-weight: bold;
    color: #0F172A;
    margin: 1.5px 0 2px 0;
  }}
  .footer-note {{
    margin-top: 8px;
    padding-top: 6px;
    border-top: 1px solid #CBD5E1;
    font-size: 6.9pt;
    color: #64748B;
  }}
  ul {{ margin: 3px 0 6px 15px; padding: 0; font-size: 7.7pt; }}
  li {{ margin-bottom: 2.5px; line-height: 1.35; }}
</style>
</head>
<body>

<!-- =========================== PÁGINA 1 =========================== -->
<div class="hero">
  <div class="kicker">Relatório Executivo de Análise de Dados  ·  Janeiro–Dezembro 2025</div>
  <h1>Diagnóstico de Queda de Receita<br>e Retenção (Churn) — VitaBox</h1>
  <p class="subtitle">Auditoria completa das bases de clientes, pedidos e cancelamentos com foco em causas mensuráveis da perda de faturamento no 2º semestre e ações priorizadas para o próximo trimestre.</p>
</div>

<div class="cover-body">
  <div class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-label">Receita Líquida</div>
      <div class="kpi-val">{brl(sm['tot_rev'])}</div>
      <div class="kpi-sub">12.962 pedidos pagos válidos</div>
    </div>
    <div class="kpi-card amber">
      <div class="kpi-label">Ticket Médio Anual</div>
      <div class="kpi-val">{brl(sm['ticket_anual'])}</div>
      <div class="kpi-sub">H1: R$ 162,50 → H2: R$ 154,00</div>
    </div>
    <div class="kpi-card alert">
      <div class="kpi-label">Churn Acumulado</div>
      <div class="kpi-val">25,0%</div>
      <div class="kpi-sub">625 de 2.500 clientes</div>
    </div>
    <div class="kpi-card alert">
      <div class="kpi-label">Mediana até Churn</div>
      <div class="kpi-val">84 dias</div>
      <div class="kpi-sub">Média: 118,0 dias (~3,9 m.)</div>
    </div>
  </div>

  <div class="callout">
    <strong>Síntese Executiva:</strong> A receita líquida recuou <strong>15,2%</strong> entre o 1º semestre (R$ 1.111.500,00) e o 2º semestre (R$ 942.788,00), combinando queda de <strong>10,5%</strong> no volume de pedidos pagos e retração de <strong>5,2%</strong> no ticket médio. O problema não está espalhado de forma uniforme: <strong>Instagram Ads e Google Ads</strong> concentram <strong>67,4%</strong> de todos os cancelamentos (churn de 36,0% e 32,0%), o plano <strong>Básico</strong> tem quase o dobro do churn do Premium (31,2% vs. 16,8%), e metade dos clientes que cancelam sai em até <strong>84 dias</strong>.
  </div>

  <h2>1. Auditoria e Qualidade dos Dados (Antes vs. Depois)</h2>
  <p>Os três arquivos CSV brutos passaram por padronização, deduplicação e testes de integridade referencial antes de qualquer agregação. A limpeza evitou uma superestimação de <strong>{brl(sm['raw_gross_sum'] - sm['tot_rev'])} (+14,7%)</strong> na receita líquida frente ao bruto sem filtros.</p>

  <table>
    <thead>
      <tr>
        <th style="width: 26%;">Verificação / Inconsistência</th>
        <th style="width: 30%;">Encontrado na base bruta</th>
        <th style="width: 26%;">Tratamento aplicado</th>
        <th class="num" style="width: 18%;">Resultado</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Duplicidades em pedidos</strong></td>
        <td>14.820 linhas brutas (312 <code>pedido_id</code> repetidos)</td>
        <td>Deduplicação (1º registro)</td>
        <td class="num">14.508 únicos</td>
      </tr>
      <tr>
        <td><strong>Status não pagos</strong></td>
        <td>cancelado (1.045), estornado (298), pendente (185)</td>
        <td>Filtro estrito <code>status = 'pago'</code></td>
        <td class="num">12.980 pagos</td>
      </tr>
      <tr>
        <td><strong>Anomalias de valor</strong></td>
        <td>18 pedidos <code>pago</code> com <code>valor_bruto &lt;= 0</code></td>
        <td>Isolados em <code>pedidos_excecoes.csv</code></td>
        <td class="num">12.962 válidos</td>
      </tr>
      <tr>
        <td><strong>Receita distorcida evitada</strong></td>
        <td>Bruto s/ filtros: {brl(sm['raw_gross_sum'])}</td>
        <td><code>valor_bruto - desconto</code></td>
        <td class="num">−{brl(sm['raw_gross_sum'] - sm['tot_rev'])}</td>
      </tr>
      <tr>
        <td><strong>Formatos e grafias mistas</strong></td>
        <td><code>dd/mm/aaaa</code> + <code>aaaa-mm-dd</code>; <code>sp</code>/<code>São Paulo</code></td>
        <td>Normalização ASCII + mapa explícito</td>
        <td class="num">0 perdas</td>
      </tr>
      <tr>
        <td><strong>Valores ausentes (nulos)</strong></td>
        <td>canal (85; 3,4%) e motivo (112; 17,9%)</td>
        <td>Rotulados como <em>“Não informado”</em></td>
        <td class="num">100% preservados</td>
      </tr>
      <tr>
        <td><strong>Integridade de JOINs</strong></td>
        <td>Risco de <em>fan-out</em> (clientes × pedidos)</td>
        <td><code>many_to_one</code> / agregações separadas</td>
        <td class="num">12.962 = 12.962</td>
      </tr>
    </tbody>
  </table>

  <div class="callout info" style="margin-top: 10px;">
    <strong>Nota de reprodutibilidade:</strong> os scripts completos em SQL (<code>sql/tratamento_e_metricas.sql</code>), Python (<code>scripts/pipeline_analise.py</code>) e Jupyter Notebook (<code>notebooks/analise_vitabox.ipynb</code>) replicam exatamente todos os números deste relatório. A distorção isolada causada apenas por duplicidades e anomalias dentro de pedidos <code>pago</code> foi de <strong>{brl(sm['raw_pago_with_dups'] - sm['tot_rev'])} (+2,07%)</strong>.
  </div>

  <div class="callout info" style="margin-top: 8px;">
    <strong>Escopo dos dados:</strong> base sintética determinística (<code>SEED = 42</code>) referente a janeiro–dezembro de 2025, construída para simulação de entrega do processo seletivo de Analista de Dados Júnior na plataforma Coneccta.
  </div>
</div>

<!-- =========================== PÁGINA 2 =========================== -->
<div class="page-break"></div>
<h2>2. Evolução Mensal da Receita Líquida e Ticket Médio (P1)</h2>
<p>A queda de faturamento foi gradual e persistente: após atingir o pico em <strong>março (R$ 196.400,00)</strong>, a receita caiu até o vale de <strong>novembro (R$ 145.200,00; −26,1%)</strong>, com leve recuperação em dezembro (R$ 150.988,00). O ticket médio recuou de R$ 164,21 em março para R$ 150,62 em novembro.</p>

<div class="chart-box">
  <img src="{img_uri('01_receita_ticket_mensal.png')}" alt="Evolução Mensal">
</div>

<table class="compact">
  <thead>
    <tr>
      <th>Período</th>
      <th class="num">Pedidos pagos válidos</th>
      <th class="num">Receita Líquida</th>
      <th class="num">Ticket Médio</th>
      <th class="num">Variação vs. H1</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>1º Semestre (Jan–Jun/2025)</strong></td>
      <td class="num">6.840</td>
      <td class="num">R$ 1.111.500,00</td>
      <td class="num">R$ 162,50</td>
      <td class="num">—</td>
    </tr>
    <tr>
      <td><strong>2º Semestre (Jul–Dez/2025)</strong></td>
      <td class="num">6.122</td>
      <td class="num">R$ 942.788,00</td>
      <td class="num">R$ 154,00</td>
      <td class="num"><span class="badge badge-red">−15,2% rec. | −10,5% vol. | −5,2% TM</span></td>
    </tr>
  </tbody>
</table>

<h2 style="margin-top: 10px;">3. Desempenho por Canal de Aquisição (P2)</h2>
<p>Os canais orgânicos entregam metade do churn e cerca de <strong>65% mais receita por cliente</strong> que a mídia paga. Embora <strong>Instagram Ads</strong> tenha trazido mais clientes (800), gerou menos receita que <strong>Indicação</strong> (500 clientes) devido ao churn de <strong>36,0%</strong>.</p>

<div class="chart-box">
  <img src="{img_uri('02_canais_receita_churn.png')}" alt="Canais Receita e Churn">
</div>

<table class="compact">
  <thead>
    <tr>
      <th>Canal de Aquisição</th>
      <th class="num">Clientes</th>
      <th class="num">Pedidos</th>
      <th class="num">Receita Líquida</th>
      <th class="num">Receita / Cliente</th>
      <th class="num">Taxa de Churn</th>
    </tr>
  </thead>
  <tbody>
    {canal_rows}
  </tbody>
</table>

<div class="callout info">
  <strong>Concentração da evasão:</strong> Instagram Ads (288 cancelamentos) e Google Ads (133 cancelamentos) somam <strong>421 de 625 saídas (67,4%)</strong>, apesar de representarem 48,6% dos clientes (1.215 de 2.500).
</div>

<!-- =========================== PÁGINA 3 =========================== -->
<div class="page-break"></div>
<h2>4. Planos e Distribuição Regional (P3)</h2>
<p>Há relação inversa clara entre faixa de plano e evasão: quanto maior o ticket médio, menor a taxa de cancelamento. Regionalmente, <strong>SP, RJ e MG concentram 68,0% da base (1.700 clientes)</strong> — porém o <strong>RJ</strong> registra churn <strong>+6,3 p.p. acima de SP</strong> (29,4% vs. 23,1%).</p>

<div class="chart-box">
  <img src="{img_uri('03_planos_estados_churn.png')}" alt="Planos e Estados" style="max-height: 82mm;">
</div>

<h3>Resumo por Plano</h3>
<table>
  <thead>
    <tr>
      <th>Plano</th>
      <th class="num">Clientes</th>
      <th class="num">Pedidos</th>
      <th class="num">Ticket Médio</th>
      <th class="num">Receita Líquida</th>
      <th class="num">Taxa de Churn</th>
    </tr>
  </thead>
  <tbody>{plano_rows}</tbody>
</table>

<div class="callout info">
  <strong>Leitura executiva dos planos:</strong> embora o plano <em>Intermediário</em> lidere em receita acumulada (R$ 866.976,00), o <em>Básico</em> concentra praticamente metade de todos os cancelamentos (<strong>312 de 625; 49,9%</strong>). Já o <em>Premium</em>, com apenas 20% dos clientes, responde por 26,7% da receita total (R$ 548.662,40) e apresenta retenção quase duas vezes superior ao <em>Básico</em>.
</div>

<h3>Distribuição e Churn por Estado (UF)</h3>
<div class="two-col">
  <div class="col">{make_uf_table(uf_left)}</div>
  <div class="col">{make_uf_table(uf_right)}</div>
</div>

<div class="callout warn" style="margin-top: 8px;">
  <strong>Atenção a mercados menores e RJ:</strong> além do <strong>RJ (29,4%; n = 425)</strong>, os estados de <strong>BA (n = 120)</strong>, <strong>GO (n = 70)</strong> e <strong>PE (n = 70)</strong> atingiram churn de <strong>30,0%</strong> — porém, por terem amostras menores, merecem monitoramento contínuo antes de conclusões estruturais, enquanto o RJ exige ação imediata pelo peso de 17,0% na base.
</div>

<!-- =========================== PÁGINA 4 =========================== -->
<div class="page-break"></div>
<h2>5. Motivos e Tempo até o Cancelamento (P4)</h2>
<p>Preço/custo-benefício (<strong>31,0%</strong>) e falta de uso/acúmulo (<strong>22,1%</strong>) somam mais da metade dos motivos declarados. O tempo ativo apresenta forte assimetria à direita: a <strong>média (118,0 dias)</strong> é puxada por clientes antigos (máx. {sm['tenure_max']} dias), enquanto a <strong>mediana de 84,0 dias (~2,8 meses)</strong> revela que metade das saídas ocorre no primeiro trimestre.</p>

<div class="chart-box">
  <img src="{img_uri('04_motivos_tempo_cancelamento.png')}" alt="Motivos e Tempo de Cancelamento" style="max-height: 70mm;">
</div>

<div class="two-col" style="margin-bottom: 4px;">
  <div class="col" style="width: 55%;">
    <table class="compact">
      <thead>
        <tr>
          <th>Motivo informado</th>
          <th class="num">Qtd.</th>
          <th class="num">%</th>
        </tr>
      </thead>
      <tbody>{mot_rows}</tbody>
    </table>
  </div>
  <div class="col" style="width: 45%;">
    <div class="callout warn" style="margin: 3px 0 0 0; padding: 7px 10px;">
      <strong>Alerta Logístico — Rio de Janeiro:</strong><br>
      No <strong>RJ</strong>, <em>Problemas na entrega</em> respondem por <strong>{rj_ent_pct}</strong> dos cancelamentos ({sm['rj_entrega_n']}/{sm['rj_tot_can']}), frente a <strong>{nrj_ent_pct}</strong> nas demais UFs ({sm['nao_rj_entrega_n']}/{sm['nao_rj_tot_can']}).<br><br>
      <strong>Quartis do tempo ativo:</strong> Q1 = 57 d · Mediana = 84 d · Q3 = 153 d.
    </div>
  </div>
</div>

<h2 style="margin-top: 8px;">6. Recomendações Prioritárias e Limitações (P5)</h2>
<div class="action-card">
  <div class="tag">Prioridade 1  ·  Aquisição (0–30 dias)</div>
  <div class="title">Requalificar criativos, segmentação e ofertas no Instagram Ads e Google Ads</div>
  Os canais pagos geram 67,4% dos cancelamentos (421/625). Testar públicos semelhantes aos clientes de <em>Indicação</em> e <em>Orgânico/SEO</em> e acompanhar retenção aos 90 dias (em vez de otimizar apenas por volume de primeiro pedido).
</div>
<div class="action-card">
  <div class="tag">Prioridade 2  ·  Retenção & Produto (30–60 dias)</div>
  <div class="title">Criar pausa temporária e entrega bimestral no plano Básico antes do 84º dia</div>
  Ataca os dois maiores motivos (preço: 31,0% e acúmulo de produtos: 22,1%) na janela crítica do 2º ao 3º mês, preservando o relacionamento ativo e evitando o cancelamento definitivo.
</div>
<div class="action-card">
  <div class="tag">Prioridade 3  ·  Operações / Logística (Imediato: 0–30 dias)</div>
  <div class="title">Auditar SLA, atrasos e avarias das transportadoras no Rio de Janeiro</div>
  Investigar a concentração de 40,0% de cancelamentos por falha de entrega no RJ (3,6× a proporção das demais UFs) e renegociar rota/parceiro logístico monitorando reclamações por 1.000 entregas.
</div>

<h3 style="margin-top: 6px;">Limitações da Base e Próximos Dados Recomendados</h3>
<ul>
  <li><strong>Sem custo de aquisição (CAC) nem verba por canal:</strong> impede calcular ROI, payback e LTV/CAC real; não se recomenda corte cego de mídia paga sem cruzar investimento financeiro.</li>
  <li><strong>Subnotificação de motivos:</strong> 17,9% dos cancelamentos (112/625) estão sem motivo informado — recomenda-se tornar o campo estruturado obrigatório no fluxo de saída.</li>
  <li><strong>Sem histórico de mudança de plano:</strong> não permite separar churn puro de migrações entre planos (<em>upgrades/downgrades</em>) nem rastrear elasticidade de cupons por safra.</li>
  <li><strong>Correlação vs. causalidade:</strong> os achados indicam associações consistentes em 2025, mas não provam causalidade isolada (ex.: o maior churn no RJ pode combinar logística e perfil de aquisição).</li>
</ul>

<div class="footer-note">
  Relatório gerado automaticamente a partir de <code>data/processed/resumo_metricas.json</code> e gráficos em <code>assets/</code> via <code>scripts/gerar_relatorio_pdf.py</code>. Dados sintéticos determinísticos (<code>SEED = 42</code>) criados para simulação do processo seletivo de Analista de Dados Júnior — Coneccta.
</div>

</body>
</html>
"""

HTML(string=html, base_url=BASE_DIR).write_pdf(OUT_PDF)
print("PDF v2 gerado:", OUT_PDF, f"({os.path.getsize(OUT_PDF):,} bytes)")
