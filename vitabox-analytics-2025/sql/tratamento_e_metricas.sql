-- =============================================================================
-- VitaBox Analytics 2025 — Pipeline de Tratamento, Auditoria e Métricas (SQL)
-- Dialeto principal: PostgreSQL (compatível com ajustes mínimos em DuckDB/BigQuery)
-- Requisitos cobertos: R1, R2, R3, R4, R5, R6, R7, R8, R9, R12
-- =============================================================================

-- DDL sugerido para carga bruta (Staging)
CREATE SCHEMA IF NOT EXISTS vitabox_raw;

CREATE TABLE IF NOT EXISTS vitabox_raw.clientes (
    cliente_id      VARCHAR(20),
    data_cadastro   VARCHAR(20),
    estado          VARCHAR(50),
    canal_aquisicao VARCHAR(50),
    plano           VARCHAR(30)
);

CREATE TABLE IF NOT EXISTS vitabox_raw.pedidos (
    pedido_id    VARCHAR(20),
    cliente_id   VARCHAR(20),
    data_pedido  VARCHAR(20),
    valor_bruto  NUMERIC(12, 2),
    desconto     NUMERIC(12, 2),
    status       VARCHAR(30)
);

CREATE TABLE IF NOT EXISTS vitabox_raw.cancelamentos (
    cliente_id        VARCHAR(20),
    data_cancelamento VARCHAR(20),
    motivo_informado  VARCHAR(100)
);

-- =============================================================================
-- 1. CAMADA TRATADA (VIEWS / CTEs REPRODUZÍVEIS)
-- =============================================================================

-- R4 / R5: Padronização de datas, UFs, planos e nulos de clientes
CREATE OR REPLACE VIEW vw_clientes_limpo AS
WITH cli_norm AS (
    SELECT
        TRIM(cliente_id) AS cliente_id,
        CASE
            WHEN TRIM(data_cadastro) ~ '^\d{4}-\d{2}-\d{2}$'
                THEN TO_DATE(TRIM(data_cadastro), 'YYYY-MM-DD')
            WHEN TRIM(data_cadastro) ~ '^\d{2}/\d{2}/\d{4}$'
                THEN TO_DATE(TRIM(data_cadastro), 'DD/MM/YYYY')
        END AS data_cadastro,
        LOWER(TRANSLATE(TRIM(estado), 'áàãâéêíóôõúçÁÀÃÂÉÊÍÓÔÕÚÇ', 'aaaaeeioooucAAAAEEIOOOUC')) AS estado_norm,
        LOWER(TRANSLATE(COALESCE(TRIM(canal_aquisicao), ''), 'áàãâéêíóôõúçÁÀÃÂÉÊÍÓÔÕÚÇ', 'aaaaeeioooucAAAAEEIOOOUC')) AS canal_norm,
        LOWER(TRANSLATE(TRIM(plano), 'áàãâéêíóôõúçÁÀÃÂÉÊÍÓÔÕÚÇ', 'aaaaeeioooucAAAAEEIOOOUC')) AS plano_norm
    FROM vitabox_raw.clientes
)
SELECT
    cliente_id,
    data_cadastro,
    CASE estado_norm
        WHEN 'sp' THEN 'SP' WHEN 'sao paulo' THEN 'SP'
        WHEN 'rj' THEN 'RJ' WHEN 'rio de janeiro' THEN 'RJ'
        WHEN 'mg' THEN 'MG' WHEN 'minas gerais' THEN 'MG'
        WHEN 'pr' THEN 'PR' WHEN 'parana' THEN 'PR'
        WHEN 'rs' THEN 'RS' WHEN 'rio grande do sul' THEN 'RS'
        WHEN 'ba' THEN 'BA' WHEN 'bahia' THEN 'BA'
        WHEN 'sc' THEN 'SC' WHEN 'santa catarina' THEN 'SC'
        WHEN 'df' THEN 'DF' WHEN 'distrito federal' THEN 'DF'
        WHEN 'go' THEN 'GO' WHEN 'goias' THEN 'GO'
        WHEN 'pe' THEN 'PE' WHEN 'pernambuco' THEN 'PE'
        ELSE UPPER(estado_norm)
    END AS estado,
    CASE canal_norm
        WHEN '' THEN 'Não informado'
        WHEN 'organico/seo' THEN 'Orgânico/SEO'
        WHEN 'indicacao' THEN 'Indicação'
        WHEN 'instagram ads' THEN 'Instagram Ads'
        WHEN 'google ads' THEN 'Google Ads'
        ELSE INITCAP(canal_norm)
    END AS canal_aquisicao,
    CASE plano_norm
        WHEN 'basico' THEN 'Básico'
        WHEN 'intermediario' THEN 'Intermediário'
        WHEN 'premium' THEN 'Premium'
        ELSE INITCAP(plano_norm)
    END AS plano
FROM cli_norm;

-- R1 / R2 / R3 / R4: Deduplicação por pedido_id, conversão de data e receita líquida
CREATE OR REPLACE VIEW vw_pedidos_dedup AS
WITH ped_ranked AS (
    SELECT
        TRIM(pedido_id)  AS pedido_id,
        TRIM(cliente_id) AS cliente_id,
        CASE
            WHEN TRIM(data_pedido) ~ '^\d{4}-\d{2}-\d{2}$'
                THEN TO_DATE(TRIM(data_pedido), 'YYYY-MM-DD')
            WHEN TRIM(data_pedido) ~ '^\d{2}/\d{2}/\d{4}$'
                THEN TO_DATE(TRIM(data_pedido), 'DD/MM/YYYY')
        END AS data_pedido,
        valor_bruto::NUMERIC(12, 2) AS valor_bruto,
        desconto::NUMERIC(12, 2)    AS desconto,
        LOWER(TRIM(status))         AS status,
        ROW_NUMBER() OVER (
            PARTITION BY TRIM(pedido_id)
            ORDER BY data_pedido
        ) AS rn
    FROM vitabox_raw.pedidos
)
SELECT
    pedido_id,
    cliente_id,
    data_pedido,
    valor_bruto,
    desconto,
    (valor_bruto - desconto)::NUMERIC(12, 2) AS valor_liquido,
    status
FROM ped_ranked
WHERE rn = 1;

-- R2 / R3: Separação transparente de exceções (status='pago' com valor_bruto <= 0)
CREATE OR REPLACE VIEW vw_pedidos_excecoes AS
SELECT *
FROM vw_pedidos_dedup
WHERE status = 'pago'
  AND valor_bruto <= 0;

CREATE OR REPLACE VIEW vw_pedidos_validos AS
SELECT *
FROM vw_pedidos_dedup
WHERE status = 'pago'
  AND valor_bruto > 0;

-- R4 / R5: Padronização de cancelamentos preservando nulos como 'Não informado'
CREATE OR REPLACE VIEW vw_cancelamentos_limpo AS
WITH can_norm AS (
    SELECT
        TRIM(cliente_id) AS cliente_id,
        CASE
            WHEN TRIM(data_cancelamento) ~ '^\d{4}-\d{2}-\d{2}$'
                THEN TO_DATE(TRIM(data_cancelamento), 'YYYY-MM-DD')
            WHEN TRIM(data_cancelamento) ~ '^\d{2}/\d{2}/\d{4}$'
                THEN TO_DATE(TRIM(data_cancelamento), 'DD/MM/YYYY')
        END AS data_cancelamento,
        LOWER(TRANSLATE(COALESCE(TRIM(motivo_informado), ''), 'áàãâéêíóôõúçÁÀÃÂÉÊÍÓÔÕÚÇ', 'aaaaeeioooucAAAAEEIOOOUC')) AS motivo_norm
    FROM vitabox_raw.cancelamentos
)
SELECT
    cliente_id,
    data_cancelamento,
    CASE motivo_norm
        WHEN '' THEN 'Não informado'
        WHEN 'preco / custo-beneficio' THEN 'Preço / custo-benefício'
        WHEN 'falta de uso / acumulo de produtos' THEN 'Falta de uso / acúmulo de produtos'
        WHEN 'problemas na entrega' THEN 'Problemas na entrega'
        WHEN 'outros' THEN 'Outros'
        ELSE INITCAP(motivo_norm)
    END AS motivo_informado
FROM can_norm;

-- R6: Base consolidada de clientes (1:1 com cancelamentos — sem fan-out)
CREATE OR REPLACE VIEW vw_base_clientes AS
SELECT
    c.cliente_id,
    c.data_cadastro,
    c.estado,
    c.canal_aquisicao,
    c.plano,
    x.data_cancelamento,
    x.motivo_informado,
    (x.data_cancelamento IS NOT NULL) AS is_churn,
    (x.data_cancelamento - c.data_cadastro) AS tempo_ativo_dias
FROM vw_clientes_limpo c
LEFT JOIN vw_cancelamentos_limpo x
       ON x.cliente_id = c.cliente_id;

-- =============================================================================
-- 2. TESTES DE SANIDADE E AUDITORIA (R1, R2, R3, R6)
-- =============================================================================

SELECT
    (SELECT COUNT(*) FROM vitabox_raw.pedidos)              AS pedidos_brutos,
    (SELECT COUNT(*) FROM vw_pedidos_dedup)                 AS pedidos_unicos,
    (SELECT COUNT(*) FROM vitabox_raw.pedidos)
      - (SELECT COUNT(*) FROM vw_pedidos_dedup)             AS duplicidades_removidas,
    (SELECT COUNT(*) FROM vw_pedidos_excecoes)              AS anomalias_pago_bruto_nao_positivo,
    (SELECT COUNT(*) FROM vw_pedidos_validos)               AS pedidos_pago_validos,
    (SELECT COUNT(*) FROM vw_pedidos_validos p
       INNER JOIN vw_base_clientes c
               ON c.cliente_id = p.cliente_id)              AS linhas_apos_join_validadas,
    (SELECT ROUND(SUM(valor_liquido), 2) FROM vw_pedidos_validos) AS receita_liquida_total;

-- =============================================================================
-- 3. CONSULTAS DE NEGÓCIO (RESPOSTAS ÀS PERGUNTAS 1 A 4)
-- =============================================================================

-- Q1a: Evolução mensal da receita líquida e do ticket médio (2025)
SELECT
    EXTRACT(MONTH FROM data_pedido)::INT                         AS mes,
    COUNT(*)                                                     AS pedidos_validos,
    ROUND(SUM(valor_bruto), 2)                                   AS receita_bruta,
    ROUND(SUM(desconto), 2)                                      AS descontos,
    ROUND(SUM(valor_liquido), 2)                                 AS receita_liquida,
    ROUND(SUM(valor_liquido) / COUNT(*), 2)                      AS ticket_medio
FROM vw_pedidos_validos
GROUP BY 1
ORDER BY 1;

-- Q1b: Comparativo 1º Semestre vs 2º Semestre
SELECT
    CASE WHEN EXTRACT(MONTH FROM data_pedido) <= 6 THEN 'H1' ELSE 'H2' END AS semestre,
    COUNT(*)                                                               AS pedidos_validos,
    ROUND(SUM(valor_liquido), 2)                                           AS receita_liquida,
    ROUND(SUM(valor_liquido) / COUNT(*), 2)                                AS ticket_medio
FROM vw_pedidos_validos
GROUP BY 1
ORDER BY 1;

-- Q2: Receita acumulada e taxa de churn por canal de aquisição
-- IMPORTANTE: receita e base de clientes agregadas separadamente para evitar fan-out!
WITH rec_canal AS (
    SELECT
        c.canal_aquisicao,
        COUNT(p.pedido_id)           AS pedidos_validos,
        ROUND(SUM(p.valor_liquido), 2) AS receita_liquida
    FROM vw_pedidos_validos p
    INNER JOIN vw_base_clientes c ON c.cliente_id = p.cliente_id
    GROUP BY 1
),
cli_canal AS (
    SELECT
        canal_aquisicao,
        COUNT(*)                                         AS clientes,
        SUM(CASE WHEN is_churn THEN 1 ELSE 0 END)        AS cancelamentos
    FROM vw_base_clientes
    GROUP BY 1
)
SELECT
    cc.canal_aquisicao,
    cc.clientes,
    cc.cancelamentos,
    ROUND(100.0 * cc.cancelamentos / cc.clientes, 1) AS churn_pct,
    rc.pedidos_validos,
    rc.receita_liquida,
    ROUND(rc.receita_liquida / cc.clientes, 2)       AS receita_por_cliente
FROM cli_canal cc
LEFT JOIN rec_canal rc ON rc.canal_aquisicao = cc.canal_aquisicao
ORDER BY rc.receita_liquida DESC;

-- Q3a: Ticket médio e taxa de churn por plano
WITH rec_plano AS (
    SELECT
        c.plano,
        COUNT(p.pedido_id)             AS pedidos_validos,
        ROUND(SUM(p.valor_liquido), 2) AS receita_liquida
    FROM vw_pedidos_validos p
    INNER JOIN vw_base_clientes c ON c.cliente_id = p.cliente_id
    GROUP BY 1
),
cli_plano AS (
    SELECT
        plano,
        COUNT(*)                                  AS clientes,
        SUM(CASE WHEN is_churn THEN 1 ELSE 0 END) AS cancelamentos
    FROM vw_base_clientes
    GROUP BY 1
)
SELECT
    cp.plano,
    cp.clientes,
    cp.cancelamentos,
    ROUND(100.0 * cp.cancelamentos / cp.clientes, 1)  AS churn_pct,
    rp.pedidos_validos,
    rp.receita_liquida,
    ROUND(rp.receita_liquida / rp.pedidos_validos, 2) AS ticket_medio
FROM cli_plano cp
LEFT JOIN rec_plano rp ON rp.plano = cp.plano
ORDER BY ticket_medio ASC;

-- Q3b: Concentração e churn por estado (UF)
SELECT
    estado,
    COUNT(*)                                                                  AS clientes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)                        AS share_clientes_pct,
    SUM(CASE WHEN is_churn THEN 1 ELSE 0 END)                                 AS cancelamentos,
    ROUND(100.0 * SUM(CASE WHEN is_churn THEN 1 ELSE 0 END) / COUNT(*), 1)    AS churn_pct
FROM vw_base_clientes
GROUP BY 1
ORDER BY clientes DESC;

-- Q4a: Motivos declarados de cancelamento
SELECT
    motivo_informado,
    COUNT(*)                                                              AS qtd,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)                    AS pct
FROM vw_base_clientes
WHERE is_churn
GROUP BY 1
ORDER BY qtd DESC;

-- Q4b: Tempo ativo até o cancelamento — média, mediana e quartis (R8)
SELECT
    COUNT(*)                                                                    AS total_cancelamentos,
    ROUND(AVG(tempo_ativo_dias), 1)                                             AS media_dias,
    PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY tempo_ativo_dias)              AS q1_dias,
    PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY tempo_ativo_dias)              AS mediana_dias,
    PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY tempo_ativo_dias)              AS q3_dias,
    MIN(tempo_ativo_dias)                                                       AS min_dias,
    MAX(tempo_ativo_dias)                                                       AS max_dias
FROM vw_base_clientes
WHERE is_churn;

-- Q4c: Drill-down logístico — Problemas na entrega no RJ vs demais estados
SELECT
    CASE WHEN estado = 'RJ' THEN 'RJ' ELSE 'Demais UFs' END AS regiao,
    COUNT(*)                                                 AS total_cancelamentos,
    SUM(CASE WHEN motivo_informado = 'Problemas na entrega' THEN 1 ELSE 0 END) AS por_entrega,
    ROUND(100.0 * SUM(CASE WHEN motivo_informado = 'Problemas na entrega' THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_entrega
FROM vw_base_clientes
WHERE is_churn
GROUP BY 1;
