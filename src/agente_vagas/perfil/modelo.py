"""Formato do perfil-mestre: a única fonte de verdade para análise ATS e CVs (regra 4).

Tudo aqui é dado pessoal. O perfil só existe em disco cifrado (`dados/perfil.enc`) e
nunca vai para log, memória ou Git.
"""

from datetime import datetime

from pydantic import BaseModel, Field


class Contato(BaseModel):
    nome: str = ""
    emails: list[str] = Field(default_factory=list)
    telefones: list[str] = Field(default_factory=list)
    localizacao: str = ""
    sites: list[str] = Field(default_factory=list)


class Experiencia(BaseModel):
    empresa: str
    cargo: str
    descricao: str = ""
    local: str = ""
    inicio: str = ""
    fim: str = ""  # vazio = emprego atual


class Formacao(BaseModel):
    instituicao: str
    curso: str = ""
    inicio: str = ""
    fim: str = ""
    notas: str = ""
    atividades: str = ""


class Certificacao(BaseModel):
    nome: str
    emissor: str = ""
    inicio: str = ""
    fim: str = ""
    url: str = ""


class Idioma(BaseModel):
    nome: str
    nivel: str = ""


class Projeto(BaseModel):
    titulo: str
    descricao: str = ""
    url: str = ""
    inicio: str = ""
    fim: str = ""


class Repositorio(BaseModel):
    nome: str
    descricao: str = ""
    linguagem: str = ""
    topicos: list[str] = Field(default_factory=list)
    url: str = ""
    estrelas: int = 0
    atualizado_em: str = ""


class PerfilGithub(BaseModel):
    usuario: str
    readme_perfil: str = ""
    repositorios: list[Repositorio] = Field(default_factory=list)


class PerfilMestre(BaseModel):
    versao: int = 1
    importado_em: datetime
    contato: Contato = Field(default_factory=Contato)
    titulo: str = ""
    resumo: str = ""
    setor: str = ""
    experiencias: list[Experiencia] = Field(default_factory=list)
    formacoes: list[Formacao] = Field(default_factory=list)
    habilidades: list[str] = Field(default_factory=list)
    certificacoes: list[Certificacao] = Field(default_factory=list)
    idiomas: list[Idioma] = Field(default_factory=list)
    projetos: list[Projeto] = Field(default_factory=list)
    cursos: list[str] = Field(default_factory=list)
    github: PerfilGithub | None = None
    arquivos_lidos: list[str] = Field(default_factory=list)
