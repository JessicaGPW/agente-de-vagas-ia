"""Conector para páginas de carreira da plataforma InHire (ex.: Radix).

Como funciona (investigado em 2026-11-28, ver ADR-0005 e memoria/conectores/inhire.md):
- A página https://<empresa>.inhire.app/vagas é montada por JavaScript.
- Ela busca as vagas na API pública https://api.inhire.app, enviando o
  cabeçalho `X-Tenant: <empresa>`. Não precisa de login.
- Lista:   GET /job-posts/public/pages            -> {"jobsPage": [...]}
- Detalhe: GET /job-posts/public/pages/{jobId}    -> descrição completa (HTML)

Boas práticas aplicadas: só leitura, uma pausa entre requisições, descrição
baixada só para vagas novas, identificação honesta no User-Agent.
"""

import html
import logging
import re
import time
import unicodedata
from collections.abc import Callable, Set
from typing import Any

import httpx

from agente_vagas.dominio.vaga import Modalidade, Vaga
from agente_vagas.seguranca.rede import obter_json
from agente_vagas.seguranca.texto_externo import limpar

API = "https://api.inhire.app"
log = logging.getLogger(__name__)

# Tudo que vem da API é tratado como não confiável: formato e tamanho conferidos.
_ID_VALIDO = re.compile(r"[A-Za-z0-9_-]{1,100}")
_LIMITE_TITULO = 300
_LIMITE_LOCAL = 200
_LIMITE_DESCRICAO = 60_000

_MODALIDADES = {
    "remote": Modalidade.REMOTO,
    "hybrid": Modalidade.HIBRIDO,
    "onsite": Modalidade.PRESENCIAL,
    "on-site": Modalidade.PRESENCIAL,
    "presential": Modalidade.PRESENCIAL,
}


def html_para_texto(conteudo: str) -> str:
    """Remove tags e entidades HTML, mantendo quebras de parágrafo."""
    blocos = r"p|div|h\d|ul|ol|li|br|tr|table|section"
    texto = re.sub(r"(?i)<\s*li[^>]*>", "\n- ", conteudo)
    texto = re.sub(rf"(?i)</?\s*(?:{blocos})\b[^>]*>", "\n", texto)
    texto = re.sub(r"<[^>]+>", "", texto)  # tags de formatação (b, i, a, span) somem sem espaço
    texto = html.unescape(texto)
    texto = re.sub(r"[ \t\xa0]+", " ", texto)
    texto = re.sub(r"\s*\n\s*", "\n", texto)
    return texto.strip()


def _slug(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")


class ConectorInHire:
    dominios: tuple[str, ...] = ("api.inhire.app",)

    def __init__(
        self,
        tenant: str,
        cliente: httpx.Client,
        *,
        nome: str | None = None,
        empresa: str | None = None,
        pausa_segundos: float = 1.0,
        dormir: Callable[[float], None] = time.sleep,
    ) -> None:
        if not re.fullmatch(r"[a-z0-9-]+", tenant):
            raise ValueError("Tenant inválido.")
        self.tenant = tenant
        self.nome = nome or tenant
        self.empresa = empresa or tenant.capitalize()
        self._cliente = cliente
        self._pausa = pausa_segundos
        self._dormir = dormir

    def _get(self, caminho: str) -> Any:
        return obter_json(self._cliente, f"{API}{caminho}", headers={"X-Tenant": self.tenant})

    def _converter(self, item: dict[str, Any], descricao: str = "") -> Vaga:
        titulo = limpar(" ".join(str(item.get("displayName", "")).split()), _LIMITE_TITULO)
        id_vaga = str(item["jobId"])
        modalidade = _MODALIDADES.get(
            str(item.get("workplaceType", "")).lower(), Modalidade.NAO_INFORMADO
        )
        return Vaga(
            fonte=self.nome,
            id_externo=id_vaga,
            titulo=titulo,
            empresa=self.empresa,
            local=limpar(str(item["location"]), _LIMITE_LOCAL) if item.get("location") else None,
            modalidade=modalidade,
            descricao=descricao,
            url=f"https://{self.tenant}.inhire.app/vagas/{id_vaga}/{_slug(titulo)}",
        )

    def buscar_vagas(self, ja_vistas: Set[str] = frozenset()) -> list[Vaga]:
        dados = self._get("/job-posts/public/pages")
        itens = dados.get("jobsPage", []) if isinstance(dados, dict) else []
        publicadas = [v for v in itens if isinstance(v, dict) and v.get("status") == "published"]

        vagas: list[Vaga] = []
        for item in publicadas:
            if not _ID_VALIDO.fullmatch(str(item.get("jobId", ""))):
                log.warning("Vaga ignorada em %s: identificador em formato inesperado.", self.nome)
                continue
            vaga = self._converter(item)
            if vaga.chave_unica not in ja_vistas:
                self._dormir(self._pausa)
                detalhe = self._get(f"/job-posts/public/pages/{vaga.id_externo}")
                bruto = detalhe.get("description") if isinstance(detalhe, dict) else None
                descricao = limpar(html_para_texto(str(bruto or "")), _LIMITE_DESCRICAO)
                vaga = self._converter(item, descricao)
            vagas.append(vaga)
        return vagas
