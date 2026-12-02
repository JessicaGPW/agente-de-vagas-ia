"""Configuração central, lida do arquivo .env (nunca versionado).

Por que assim: segredos ficam fora do código. `SecretStr` impede que uma chave
apareça por acidente em logs ou mensagens de erro (ela vira '**********').
"""

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ_PROJETO = Path(__file__).resolve().parents[2]


class Configuracao(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=RAIZ_PROJETO / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,  # linha vazia no .env conta como "não configurado"
    )

    anthropic_api_key: SecretStr | None = None
    # Alternativa à Anthropic na análise ATS (ADR-0015): usa o crédito do OpenRouter.
    openrouter_api_key: SecretStr | None = None
    github_token: SecretStr | None = None
    # Usuário público do GitHub lido na Etapa 3 (não é segredo). Ex.: GITHUB_USUARIO=seu-usuario
    github_usuario: str | None = None
    telegram_bot_token: SecretStr | None = None
    telegram_chat_id: str | None = None
    database_url: SecretStr | None = None

    # Chave Fernet (base64) para cifrar dados pessoais. Gere com:
    #   python -m agente_vagas gerar-chave
    chave_criptografia: SecretStr | None = None
    # Chave PÚBLICA das autorizações de candidatura (ADR-0009): só confere bilhetes.
    # A PRIVADA, que assina, não fica aqui: fica em .env.portao (ADR-0021/0022).
    chave_autorizacao_publica: str | None = None

    # Dado pessoal: fica só no .env. Usada apenas quando a vaga informa salário.
    pretensao_salarial_minima: int | None = Field(default=None, ge=0)
    # Dado pessoal: contatos que vão no topo do CV (Etapa 5). Só no documento, nunca na IA.
    cv_email: str | None = Field(
        default=None, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    cv_telefone: str | None = Field(default=None, max_length=40, pattern=r"^[0-9+()\s.-]{8,40}$")

    # Regra 5: o modelo mais barato que resolve. Pontuar vagas é classificação: Haiku.
    modelo_analise: str = "claude-haiku-5-5"
    modelo_analise_openrouter: str = "anthropic/claude-haiku-5.5"
    # auto: usa a Anthropic se ANTHROPIC_API_KEY existir; senão, o OpenRouter.
    provedor_analise: Literal["auto", "anthropic", "openrouter"] = "auto"
    limite_analises_por_rodada: int = Field(default=30, ge=1, le=200)
    # Regra 5: escrever CV pede um modelo maior (ADR-0017). Usa o mesmo provedor da análise.
    modelo_cv: str = "claude-sonnet-5-5"
    modelo_cv_openrouter: str = "anthropic/claude-sonnet-5.5"

    limite_candidaturas_dia: int = Field(default=3, ge=0, le=20)
    nota_alerta: int = Field(default=80, ge=0, le=100)
    # Vagas com nota ATS abaixo disto ficam fora da lista e do CV (ADR-0018).
    nota_minima: int = Field(default=50, ge=0, le=100)
    validade_autorizacao_horas: int = Field(default=24, ge=1, le=24)  # REGRAS.md, regra 3

    @field_validator("modelo_analise_openrouter", "modelo_cv_openrouter")
    @classmethod
    def _so_modelos_claude(cls, valor: str) -> str:
        """ADR-0015: pelo OpenRouter só vão modelos da Anthropic (mesma política de dados)."""
        if not re.fullmatch(r"anthropic/[a-z0-9][a-z0-9.\-]{0,80}", valor):
            raise ValueError("Pelo OpenRouter, use só modelos 'anthropic/...' (ADR-0015).")
        return valor

    arquivo_dominios: Path = RAIZ_PROJETO / "config" / "dominios_permitidos.toml"
    arquivo_criterios: Path = RAIZ_PROJETO / "config" / "criterios.toml"
    arquivo_empresas: Path = RAIZ_PROJETO / "config" / "empresas.toml"
    arquivo_refinamentos: Path = RAIZ_PROJETO / "dados" / "refinamentos.json"
    arquivo_perfil: Path = RAIZ_PROJETO / "dados" / "perfil.enc"
    arquivo_candidaturas: Path = RAIZ_PROJETO / "dados" / "candidaturas.enc"
    pasta_exports: Path = RAIZ_PROJETO / "exports"
    pasta_cvs: Path = RAIZ_PROJETO / "cvs"


@lru_cache
def obter_configuracao() -> Configuracao:
    return Configuracao()


# Começa com ".env." de propósito (ADR-0022): a guarda do agente de IA já bloqueia esse
# nome no Read e no terminal. O nome antigo, "portao.env", passava pelo terminal.
ARQUIVO_PORTAO = RAIZ_PROJETO / ".env.portao"
ARQUIVO_PORTAO_ANTIGO = RAIZ_PROJETO / "portao.env"
NOME_CHAVE_PRIVADA = "CHAVE_AUTORIZACAO_PRIVADA"


class ConfiguracaoPortao(BaseSettings):
    """Só o portão de aprovação lê isto (ADR-0021).

    A chave que ASSINA autorizações fica num arquivo separado, `.env.portao`. A rotina,
    a análise, o CV e o Candidator leem só o `.env`, então essa chave nunca entra na
    memória deles. Se um desses processos for enganado ou tiver um defeito, ele não tem
    a chave para fabricar uma aprovação.
    """

    model_config = SettingsConfigDict(
        env_file=ARQUIVO_PORTAO,
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,
    )

    chave_autorizacao_privada: SecretStr | None = None


def chave_privada_no_env_principal(arquivo: Path | None = None) -> bool:
    """True se a chave privada ainda está no .env dos agentes (deveria estar em .env.portao)."""
    arquivo = arquivo or RAIZ_PROJETO / ".env"
    if not arquivo.exists():
        return False
    padrao = re.compile(rf"^\s*{NOME_CHAVE_PRIVADA}\s*=\s*\S")
    with arquivo.open(encoding="utf-8-sig") as linhas:
        return any(padrao.match(linha) for linha in linhas)
