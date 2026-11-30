"""O que do perfil-mestre vai para a IA: só a carreira, nunca os contatos.

Regra 2 (dado pessoal) e regra 5 (economia): nome, e-mails, telefones, endereço e
sites ficam de fora; descrições longas são resumidas no limite de cada campo.
"""

import hashlib

from agente_vagas.perfil.modelo import PerfilMestre

LIMITE_DESCRICAO = 1200
MAX_REPOSITORIOS = 15


def _corte(texto: str, limite: int) -> str:
    return texto if len(texto) <= limite else texto[: limite - 1] + "…"


def perfil_para_ia(perfil: PerfilMestre) -> str:
    linhas: list[str] = []
    if perfil.titulo:
        linhas.append(f"Título: {perfil.titulo}")
    if perfil.resumo:
        linhas.append(f"Resumo: {_corte(perfil.resumo, LIMITE_DESCRICAO)}")
    if perfil.experiencias:
        linhas.append("\nExperiências:")
        for e in perfil.experiencias:
            linhas.append(f"- {e.cargo} | {e.empresa} | {e.inicio or '?'} a {e.fim or 'atual'}")
            if e.descricao:
                linhas.append(f"  {_corte(e.descricao, LIMITE_DESCRICAO)}")
    if perfil.formacoes:
        linhas.append("\nFormação:")
        for f in perfil.formacoes:
            periodo = f"{f.inicio or '?'} a {f.fim or '?'}"
            linhas.append(f"- {f.curso or '-'} | {f.instituicao} | {periodo}")
    if perfil.habilidades:
        linhas.append(f"\nCompetências: {', '.join(perfil.habilidades)}")
    if perfil.certificacoes:
        linhas.append(f"Certificações: {', '.join(c.nome for c in perfil.certificacoes)}")
    if perfil.idiomas:
        idiomas = ", ".join(f"{i.nome} ({i.nivel})" if i.nivel else i.nome for i in perfil.idiomas)
        linhas.append(f"Idiomas: {idiomas}")
    if perfil.cursos:
        linhas.append(f"Cursos: {', '.join(perfil.cursos)}")
    if perfil.projetos:
        linhas.append("\nProjetos:")
        for p in perfil.projetos:
            linhas.append(f"- {p.titulo}: {_corte(p.descricao, 300)}")
    if perfil.github and perfil.github.repositorios:
        linhas.append("\nRepositórios públicos no GitHub:")
        for r in perfil.github.repositorios[:MAX_REPOSITORIOS]:
            topicos = f" [{', '.join(r.topicos)}]" if r.topicos else ""
            linhas.append(f"- {r.nome} ({r.linguagem or '-'}){topicos}: {_corte(r.descricao, 200)}")
    return "\n".join(linhas)


def versao_do_perfil(texto: str) -> str:
    """Impressão digital do perfil enviado: se o perfil mudar, as vagas são reanalisadas."""
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]
