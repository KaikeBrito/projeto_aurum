"""Caminhos e parâmetros do Aurum. Nenhum número do método fica fora daqui."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("AURUM_DATA_DIR", ROOT / "dados"))
OUTPUT_DIR = Path(os.getenv("AURUM_OUTPUT_DIR", ROOT / "outputs"))
UNIVERSE_FILE = ROOT / "dados" / "universo" / "composicao_ibovespa.csv"

# Preços baixados depois, para papéis que vieram vazios no download original.
EXTRA_PRICES_DIR = ROOT / "dados" / "precos_complementares"
COTAHIST_DIR = ROOT / "dados" / "cotahist"
# Correções do mapeamento automático e códigos de empresas que mudaram de nome ou saíram da bolsa.
FRE_DIR = DATA_DIR / "cvm" / "fre"  # Formulário de Referência: número de ações
CNPJ_FILE = ROOT / "dados" / "universo" / "cnpj_por_codigo.csv"
BDR_SUFFIXES = ("31", "32", "33", "34", "35", "39")  # recibos de empresas estrangeiras

# Regra usada para reconstruir o universo de cada época
REBALANCE_MONTHS = (1, 5, 9)
INDEX_COVERAGE = 0.85
INDEX_PRESENCE = 0.95
INDEX_MIN_VOLUME_SHARE = 0.001
SPLIT_MOVE = 0.40

BENCHMARK = "^BVSP"
START = "2012-01-01"
# Daqui em diante é período de teste: nenhum peso ou parâmetro é escolhido olhando para ele.
TEST_START = "2021-01-01"

# Carteira e custos
TOP_N = 10
COST_BPS = 5.0       # corretagem e emolumentos, por valor negociado
SLIPPAGE_BPS = 10.0  # impacto de preço, por valor negociado
RF_ANNUAL = 0.11     # referência já usada no projeto; ver sensibilidade no notebook 05

# Qualidade dos dados
MAX_DAILY_MOVE = 0.50   # retorno diário acima disso é tratado como erro de ajuste
MAX_FILING_AGE_DAYS = 270
VOL_WINDOW = 63
VOL_MIN_OBS = 30
WINSOR = 0.01

# Valor de mercado que muda muito mais do que o preço explica indica ações fora de sincronia
# (desdobramento ou grupamento). Fica vazio; se o nível novo persistir, passa a ser aceito.
CAP_JUMP = 0.5          # em log: aceita de 0,61x a 1,65x
CAP_MAX_SUSPECT = 6     # meses

SECTOR_FILE = DATA_DIR / "cvm" / "cadastro" / "cad_cia_aberta.csv"
IPE_DIR = DATA_DIR / "cvm" / "ipe"  # documentos eventuais (fatos relevantes e comunicados)
TRACKING_FILE = ROOT / "acompanhamento" / "carteiras.csv"
MIN_SECTOR = 4            # nomes mínimos para comparar dentro do setor
MAX_DIVIDEND_YIELD = 0.25  # ao ano; acima disso é tratado como erro de dado

PROCESSED_DIR = DATA_DIR / "processados"  # saída do tratamento (ETL)
COMPLEMENTARY_TICKERS = ["ALOS3", "CXSE3", "VIVA3"]  # vieram vazios no download de preços original

# Score completo, pesos fixados antes de ver o resultado (docs/pre_registro_rodada_3.md)
BLOCKS_COMPLETE: dict[str, tuple[float, int]] = {
    "qualidade": (0.30, 1), "valor": (0.30, 1), "momentum": (0.30, 1), "recompra": (0.10, 1)}

FCA_DIR = DATA_DIR / "cvm" / "fca"  # Formulário Cadastral: código de negociação de cada empresa
NEFIN_FILE = DATA_DIR / "nefin" / "nefin_factors.csv"  # fatores brasileiros (NEFIN/FEA-USP)
# Universo amplo: liquidez mínima, medida nos 12 meses anteriores a cada rebalanceamento
WIDE_PRESENCE = 0.80             # fração dos pregões com negócio
WIDE_MIN_DAILY_VOLUME = 1_000_000.0  # mediana diária, em reais

WIDE_SLIPPAGE_BPS = 25.0         # ações menos negociadas custam mais para comprar e vender
NEWEY_WEST_LAGS = 6

# Estruturas de carteira alternativas (docs/pre_registro_rodada_4.md)
BROAD_TOP_N = 25
BROAD_SECTOR_CAP = 0.30
BROAD_BUFFER = 40                  # quem segue entre os 40 primeiros não é vendido
QUARTER_MONTHS = (3, 6, 9, 12)

# Pesos do score: métrica -> (peso, direção)
WEIGHTS: dict[str, tuple[float, int]] = {
    "roic": (0.20, 1),
    "roe": (0.15, 1),
    "margem_ebit": (0.10, 1),
    "margem_liquida": (0.10, 1),
    "div_liq_ebit": (0.15, -1),
    "liquidez_corrente": (0.10, 1),
    "giro_ativo": (0.05, 1),
    "volatilidade": (0.15, -1),
}
MIN_METRICS = 4

# Momentum 12-1: retorno acumulado de 12 meses sem o mês mais recente (que tende a reverter).
MOMENTUM_MONTHS = 12
MOMENTUM_SKIP = 1
# Pesos dos blocos, fixados antes de ver o resultado. Cada um é (peso, direção).
BLOCKS_MOMENTUM: dict[str, tuple[float, int]] = {"score": (2 / 3, 1), "momentum": (1 / 3, 1)}
BLOCKS_FACTORS: dict[str, tuple[float, int]] = {"score": (1 / 3, 1), "valor": (1 / 3, 1), "momentum": (1 / 3, 1)}
MIN_METRICS_FINANCIAL = 3  # bancos só têm roe, margem líquida e volatilidade aplicáveis
