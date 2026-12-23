# Diagnóstico de Receita e Churn da VitaBox (2025)

Análise técnica ponta a ponta dos três arquivos operacionais da VitaBox (`clientes.csv`, `pedidos.csv` e `cancelamentos.csv`) referentes a **janeiro–dezembro de 2025**. Todo o pipeline é determinístico, auditável e reproduzível em SQL e Python.

> **Nota sobre os dados:** os CSVs deste repositório são sintéticos e foram gerados de forma determinística (`SEED = 42`) por `scripts/gerar_dados_simulados.py` para simulação realista do desafio de **Analista de Dados Júnior** na plataforma Coneccta.

## Resumo Executivo

| Indicador (2025) | Resultado | Observação |
| :--- | ---: | :--- |
| **Receita líquida anual** | **R$ 2.054.288,00** | Somente pedidos `pago` válidos (`valor_bruto > 0`, líquidos de desconto) |
| **Pedidos pagos válidos** | **12.962** | Após remoção de 312 duplicidades e 18 anomalias |
| **Ticket médio anual** | **R$ 158,49** | Caiu de R$ 162,50 (1º sem.) para R$ 154,00 (2º sem.) |
| **Taxa de churn acumulada** | **25,0%** | 625 cancelamentos em uma base de 2.500 clientes |
| **Tempo ativo até o churn** | **84 dias (mediana)** | Média de 118,0 dias (cauda direita até 508 dias) |

## 1. Tratamento e Qualidade dos Dados (Antes vs. Depois)

| Etapa de auditoria | Volume / Impacto | Decisão aplicada |
| :--- | :--- | :--- |
| Duplicidades exatas (`pedido_id`) | **312** linhas (`14.820 → 14.508`) | Removidas mantendo o 1º registro (`ROW_NUMBER()` / `drop_duplicates`) |
| Status não pagos | `cancelado`: 1.045 · `estornado`: 298 · `pendente`: 185 | Excluídos do cálculo de receita líquida |
| Anomalias `pago` (`valor_bruto <= 0`) | **18** pedidos (10 zerados, 8 negativos) | Separados em `data/processed/pedidos_excecoes.csv` |
| Distorção financeira evitada | **R$ 301.577,12 (+14,7%)** vs. bruto sem filtros | **R$ 42.570,72 (+2,07%)** apenas por duplicatas e anomalias `pago` |
| Datas e categorias divergentes | `dd/mm/aaaa` + `aaaa-mm-dd`, UFs/planos/canais/motivos | Padronização explícita com verificação de zero perdas |
| Valores nulos preservados | `canal_aquisicao`: **85** (3,4%) · `motivo_informado`: **112** (17,9%) | Agrupados como `"Não informado"` (sem descarte silencioso) |
| Integridade de cruzamentos | `pedidos_validos` = `12.962` antes e após `JOIN` | Validação `many_to_one` / `one_to_one` contra *fan-out* |

## 2. Principais Achados (Respostas às 5 Perguntas)

1. **Receita líquida e ticket médio mensal:** A receita líquida total foi de **R$ 2.054.288,00** (ticket médio **R$ 158,49**). No 1º semestre foram **6.840 pedidos** (receita **R$ 1.111.500,00**; ticket **R$ 162,50**), caindo no 2º semestre para **6.122 pedidos (-10,5%)**, receita de **R$ 942.788,00 (-15,2%)** e ticket de **R$ 154,00 (-5,2%)**. Pico em **março (R$ 196.400,00)** e vale em **novembro (R$ 145.200,00; -26,1%)**.
2. **Canais de aquisição (receita × churn):** **Orgânico/SEO** (700 cli.; **R$ 712.400,00**; churn **16,0%**) e **Indicação** (500 cli.; **R$ 528.900,00**; churn **14,0%**) lideram receita e retenção. Já a mídia paga concentra **67,4% dos cancelamentos (421/625)**: **Instagram Ads** (800 cli.; **R$ 498.500,00**; churn **36,0%**) e **Google Ads** (415 cli.; **R$ 264.188,00**; churn **32,0%**). **Não informado**: 85 cli., **R$ 50.300,00**, churn **25,9%**.
3. **Planos e estados:** **Básico** (1.000 cli.; churn **31,2%**; TM **R$ 118,40**), **Intermediário** (1.000 cli.; churn **22,9%**; TM **R$ 164,20**) e **Premium** (500 cli.; churn **16,8%**; TM **R$ 239,80**). Regionalmente, **SP, RJ e MG** concentram **68,0%** da base (1.700 cli.), com churn elevado no **RJ (29,4%)** frente a **SP (23,1%)**.
4. **Motivos e tempo até o cancelamento:** Nos 625 cancelamentos: **Preço / custo-benefício** (194; **31,0%**), **Falta de uso / acúmulo** (138; **22,1%**), **Não informado** (112; **17,9%**), **Problemas na entrega** (106; **17,0%**) e **Outros** (75; **12,0%**). O tempo ativo médio foi de **118,0 dias (~3,9 meses)**, mas a **mediana foi de 84,0 dias (~2,8 meses)** — metade das saídas ocorre no primeiro trimestre.
   - *Destaque regional:* no **RJ**, problemas na entrega representam **40,0% dos cancelamentos (50/125)** contra **11,2% (56/500)** nas demais UFs.
5. **Recomendações e limitações:**
   - **Ação 1 (Aquisição):** revisar criativos, segmentação e ofertas de entrada no Instagram Ads e Google Ads para reduzir a entrada de assinantes de baixa permanência.
   - **Ação 2 (Retenção):** lançar opção de pausa temporária ou entrega bimestral no plano Básico entre o 2º e o 3º mês (antes da mediana de 84 dias), atacando preço e acúmulo de produtos.
   - **Ação 3 (Logística):** auditar atrasos/avarias de transportadoras no RJ para atacar a discrepância de 40,0% em cancelamentos por entrega.
   - **Limitações da base:** ausência de CAC/investimento por canal impede calcular ROI/LTV real (não justifica corte cego de verba); 17,9% dos cancelamentos sem motivo declarado; ausência de histórico de troca de plano; dados mostram correlação observacional, não causalidade definitiva.

## Visualizações

![Evolução Mensal](assets/01_receita_ticket_mensal.png)
![Canais](assets/02_canais_receita_churn.png)
![Planos e Estados](assets/03_planos_estados_churn.png)
![Motivos e Tempo](assets/04_motivos_tempo_cancelamento.png)

## Estrutura do Repositório

```text
vitabox-analytics-2025/
├── README.md                              # Resumo executivo e documentação
├── relatorio_vitabox_2025.pdf             # Relatório visual executivo (4 páginas)
├── requirements.txt                       # Dependências Python
├── data/
│   ├── raw/                               # 3 CSVs brutos com inconsistências plantadas
│   └── processed/                         # Bases limpas, exceções e resumo_metricas.json
├── sql/
│   └── tratamento_e_metricas.sql          # Pipeline SQL completo (CTEs + sanity checks)
├── scripts/
│   ├── gerar_dados_simulados.py           # Gerador determinístico (SEED=42)
│   ├── pipeline_analise.py                # Limpeza, métricas e gráficos em Python
│   └── gerar_relatorio_pdf.py             # Gerador do relatório PDF em WeasyPrint
├── notebooks/
│   └── analise_vitabox.ipynb              # Notebook exploratório com saídas executadas
└── assets/                                # 4 gráficos executivos em PNG (220 DPI)
```

## Como Reproduzir

```bash
pip install -r requirements.txt
python scripts/gerar_dados_simulados.py
python scripts/pipeline_analise.py
python scripts/gerar_relatorio_pdf.py
```

Para executar a camada analítica em PostgreSQL, carregue os três CSVs de `data/raw/` no schema `vitabox_raw` e execute `sql/tratamento_e_metricas.sql`.
