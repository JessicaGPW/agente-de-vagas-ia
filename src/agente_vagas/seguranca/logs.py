"""Camada 7: logs sem dados pessoais.

Um filtro mascara e-mail, telefone, CPF, senhas em endereços e chaves de API antes
de qualquer linha de log ser escrita. Mesmo que um programador erre, o dado não vaza.
A máscara vale para a linha INTEIRA, inclusive o rastro de erro (traceback), que
costuma repetir valores que estavam na memória quando o erro aconteceu.
"""

import logging
import re

# Linhas maiores que isto são cortadas antes de mascarar: evita que um texto gigante
# (ex.: uma descrição de vaga inteira) deixe o programa lento ao procurar padrões.
LIMITE_LINHA = 8000

_PADROES: tuple[tuple[re.Pattern[str], str], ...] = (
    # senha dentro de endereço: postgresql://usuario:SENHA@servidor
    (re.compile(r"(?<=://)[^/\s:@]+:[^/\s@]+@"), "[CREDENCIAIS]@"),
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"), "[CHAVE-API]"),
    (re.compile(r"sk-or-[A-Za-z0-9_\-]{10,}"), "[CHAVE-API]"),  # OpenRouter (ADR-0015)
    (re.compile(r"\b(?:ghp|gho|ghs|ghu|ghr|github_pat)_[A-Za-z0-9_]{20,}\b"), "[TOKEN-GITHUB]"),
    # Sem \b no começo: na URL do Telegram o token vem colado em "bot" (".../bot123:ABC").
    (re.compile(r"(?<![0-9])\d{8,10}:[A-Za-z0-9_\-]{30,}"), "[TOKEN-TELEGRAM]"),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/\-]{16,}=*"), "Bearer [TOKEN]"),
    # CHAVE_X=valor, senha: valor, password=valor, token=valor
    (
        re.compile(
            r"(?i)\b((?:chave|senha|password|passwd|secret|token|api_?key)\w*\s*[=:]\s*)\S+"
        ),
        r"\1[SEGREDO]",
    ),
    (re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,255}\.[A-Za-z]{2,24}"), "[EMAIL]"),
    (re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "[CPF]"),
    (re.compile(r"(?:\+?55\s?)?\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b"), "[TELEFONE]"),
)


def mascarar(texto: str) -> str:
    if len(texto) > LIMITE_LINHA:
        texto = texto[:LIMITE_LINHA] + " [...cortado]"
    for padrao, substituto in _PADROES:
        texto = padrao.sub(substituto, texto)
    return texto


class FiltroDadosPessoais(logging.Filter):
    """Mascara a mensagem (com os argumentos já aplicados)."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = mascarar(record.getMessage())
        record.args = None
        return True


class FormatadorSeguro(logging.Formatter):
    """Mascara a linha final, incluindo traceback e stack, depois de formatada."""

    def format(self, record: logging.LogRecord) -> str:
        return mascarar(super().format(record))


def configurar_logs(nivel: int = logging.INFO) -> None:
    manipulador = logging.StreamHandler()
    manipulador.addFilter(FiltroDadosPessoais())
    manipulador.setFormatter(FormatadorSeguro("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    raiz = logging.getLogger()
    raiz.handlers = [manipulador]
    raiz.setLevel(nivel)
    # As bibliotecas HTTP registram cada endereço chamado; o do Telegram leva o token.
    # A máscara acima já cobre, mas não há motivo para registrar esses endereços.
    for biblioteca in ("httpx", "httpx2", "httpcore"):
        logging.getLogger(biblioteca).setLevel(logging.WARNING)
