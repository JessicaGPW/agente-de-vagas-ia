"""Linha de comando: `python -m agente_vagas <comando>`."""

import argparse
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from agente_vagas import __version__
from agente_vagas.config import (
    ARQUIVO_PORTAO_ANTIGO,
    ConfiguracaoPortao,
    chave_privada_no_env_principal,
    obter_configuracao,
)
from agente_vagas.seguranca.autorizacao import gerar_par_de_chaves
from agente_vagas.seguranca.cripto import gerar_chave
from agente_vagas.seguranca.logs import configurar_logs

if TYPE_CHECKING:
    from agente_vagas.banco.modelos import VagaRegistro
    from agente_vagas.banco.repositorio import RepositorioVagas
    from agente_vagas.dominio.vaga import Vaga
    from agente_vagas.notificador import Telegram
    from agente_vagas.provedores_ia import Provedor
    from agente_vagas.seguranca.cripto import Cofre
    from agente_vagas.seguranca.texto_externo import Suspeita

log = logging.getLogger("agente_vagas")

TAMANHO_CODIGO = 8  # código curto da vaga: começo do identificador que aparece no link do site
CODIGO_VALIDO = r"[A-Za-z0-9_-]{1,100}"
MAX_CVS_POR_VEZ = 5


def _verificar() -> int:
    """Confere se o ambiente está pronto, sem nunca mostrar valores de segredos."""
    cfg = obter_configuracao()
    itens = {
        "ANTHROPIC_API_KEY ou OPENROUTER_API_KEY": cfg.anthropic_api_key or cfg.openrouter_api_key,
        "CHAVE_CRIPTOGRAFIA": cfg.chave_criptografia,
        "CHAVE_AUTORIZACAO_PUBLICA": cfg.chave_autorizacao_publica,
        "DATABASE_URL": cfg.database_url,
        "TELEGRAM_BOT_TOKEN": cfg.telegram_bot_token,
    }
    faltando = [nome for nome, valor in itens.items() if valor is None]
    for nome, valor in itens.items():
        print(f"  {'OK ' if valor else '-- '} {nome}")
    print(f"  OK  Lista de domínios: {cfg.arquivo_dominios.exists()}")
    portao = ConfiguracaoPortao().chave_autorizacao_privada
    print(f"  {'OK ' if portao else '-- '} CHAVE_AUTORIZACAO_PRIVADA (em .env.portao)")
    if portao is None:
        faltando.append("CHAVE_AUTORIZACAO_PRIVADA")
    if chave_privada_no_env_principal():
        print("\n  !! A CHAVE_AUTORIZACAO_PRIVADA ainda está no .env (ADR-0021).")
        print("     Rode .\\scripts\\configurar.ps1: ele move a chave para .env.portao.")
    if ARQUIVO_PORTAO_ANTIGO.exists():
        print("\n  !! Ainda existe o arquivo antigo portao.env (ADR-0022).")
        print("     Rode .\\scripts\\configurar.ps1: ele o renomeia para .env.portao.")
    if faltando:
        print(f"\nAinda faltam {len(faltando)} itens (normal nas primeiras etapas).")
    return _verificar_computador()


def _verificar_computador() -> int:
    """Pasta sincronizada com nuvem e permissões dos arquivos com segredos e dados pessoais."""
    from agente_vagas.config import RAIZ_PROJETO
    from agente_vagas.seguranca.ambiente import acesso_de_outros, pasta_sincronizada

    problemas = 0
    servico = pasta_sincronizada(RAIZ_PROJETO)
    if servico:
        problemas += 1
        print(f"\n  !! O projeto está dentro de uma pasta sincronizada ({servico}).")
        print("     O .env e o export do LinkedIn iriam para a nuvem. Mova o projeto para")
        print("     uma pasta fora dela, por exemplo C:\\projetos\\agente-vagas.")
    for nome in (".env", ".env.portao", "dados", "exports", "cvs"):
        outros = acesso_de_outros(RAIZ_PROJETO / nome)
        if outros:
            problemas += 1
            print(f"\n  !! {nome} pode ser lido por: {', '.join(outros)}.")
            print("     Rode o configurar de novo: .\\scripts\\configurar.ps1 (Windows)")
            print("     ou ./scripts/configurar.sh (macOS e Linux).")
    if problemas == 0:
        print("  OK  Projeto fora de pasta de nuvem e arquivos protegidos")
    return 1 if problemas else 0


def _repositorio() -> "RepositorioVagas | None":
    """Abre o banco e aplica migrações pendentes. None se o banco não estiver configurado/no ar."""
    from sqlalchemy.exc import OperationalError

    from agente_vagas.banco.conexao import atualizar_estrutura, criar_engine, fabrica_de_sessoes
    from agente_vagas.banco.repositorio import RepositorioVagas

    url = obter_configuracao().database_url
    if url is None:
        print("Aviso: DATABASE_URL não configurado; as vagas não serão gravadas.")
        return None
    engine = criar_engine(url.get_secret_value())
    try:
        atualizar_estrutura(engine)
    except OperationalError:
        print("Aviso: banco fora do ar. Rode `docker compose up -d banco`. Seguindo sem gravar.")
        return None
    return RepositorioVagas(fabrica_de_sessoes(engine))


def _coletar(forcar: bool = False) -> int:
    """Busca vagas, aplica os filtros, grava no banco e mostra no terminal.

    Regra 2: no máximo uma coleta por dia por fonte, a não ser com `--forcar`.
    """
    from datetime import datetime

    import httpx

    from agente_vagas.coleta import conectores_ativos
    from agente_vagas.filtros import Criterios, filtrar
    from agente_vagas.refinamentos import Refinamentos, sugerir_por_cargo

    cfg = obter_configuracao()
    refinamentos = Refinamentos(cfg.arquivo_refinamentos)
    criterios = Criterios.carregar(
        cfg.arquivo_criterios, cfg.pretensao_salarial_minima, refinamentos.termos_aprovados()
    )
    repo = _repositorio()

    hoje = datetime.now().astimezone().date()
    for conector in conectores_ativos():
        ultima = repo.ultima_coleta(conector.nome) if repo else None
        if ultima and ultima.astimezone().date() == hoje and not forcar:
            print(f"{conector.nome} já foi coletada hoje (às {ultima.astimezone():%H:%M}).")
            print("  Uma coleta por dia por site (regra 2). Para repetir: coletar --forcar")
            continue
        conhecidas = repo.descricoes_conhecidas(conector.nome) if repo else {}
        print(f"Buscando vagas em {conector.nome} ({len(conhecidas)} já conhecidas)...")
        try:
            vagas = conector.buscar_vagas(ja_vistas=set(conhecidas))
        except httpx.HTTPError as erro:
            log.error("Falha ao buscar vagas em %s: %s", conector.nome, erro)
            return 1
        # Vagas já vistas vêm sem descrição (economia): recupera do banco para refiltrar.
        vagas = [
            v.model_copy(update={"descricao": conhecidas[v.chave_unica]})
            if not v.descricao and v.chave_unica in conhecidas
            else v
            for v in vagas
        ]
        resultado = filtrar(vagas, criterios)
        motivos: dict[str, str | None] = {v.chave_unica: None for v in resultado.aprovadas}
        motivos |= {v.chave_unica: m for v, m in resultado.descartadas}

        print(f"\n{conector.nome}: {len(vagas)} vagas, {len(resultado.aprovadas)} passaram")
        for v in resultado.aprovadas:
            marca = "NOVA " if v.chave_unica not in conhecidas else ""
            print(f"  + {marca}{v.titulo} | {v.modalidade.value} | {v.local or '?'}")
            print(f"    {v.url}")
        contagem: dict[str, int] = {}
        for _, motivo in resultado.descartadas:
            contagem[motivo] = contagem.get(motivo, 0) + 1
        if contagem:
            print("\nDescartadas por motivo:")
            for motivo, qtd in sorted(contagem.items(), key=lambda m: -m[1]):
                print(f"  - {motivo}: {qtd}")
        elif criterios == Criterios(pretensao_minima=criterios.pretensao_minima):
            print("\nSem filtro: config/criterios.toml está sem critérios, então todas passaram.")
        suspeitas = _avisar_suspeitas(conector.nome, vagas, guardar=repo is not None)

        if repo:
            resumo = repo.registrar_coleta(conector.nome, vagas, motivos, suspeitas=suspeitas)
            print(
                f"\nBanco: {resumo.novas} novas, {resumo.atualizadas} já conhecidas, "
                f"{resumo.encerradas} saíram do site."
            )

        novas = sugerir_por_cargo(resultado.aprovadas, refinamentos, criterios)
        refinamentos.salvar()
        if novas:
            print(f"\n{len(novas)} sugestão(ões) nova(s) de filtro. Veja com:")
            print("  python -m agente_vagas refinamentos")
    return 0


def _avisar_suspeitas(
    fonte: str, vagas: "list[Vaga]", guardar: bool = True
) -> "dict[str, Suspeita]":
    """Regra 2: vaga que tenta dar ordens à IA ou traz link perigoso vira suspeita (ADR-0018).

    Sem banco (`guardar=False`) não há histórico para o comando `suspeitas`: o trecho
    é mostrado aqui mesmo, para a pessoa conferir na hora (ADR-0025).
    """
    from agente_vagas.seguranca.texto_externo import avaliar_suspeita

    suspeitas = {}
    for v in vagas:
        suspeita = avaliar_suspeita(f"{v.titulo}\n{v.descricao}")
        if suspeita:
            suspeitas[v.chave_unica] = suspeita
            log.warning(
                "Vaga suspeita em %s (%s): %s", fonte, v.id_externo, "; ".join(suspeita.sinais)
            )
            print(f"\n  ! SUSPEITA: '{v.titulo}' ({'; '.join(suspeita.sinais)}).")
            if guardar:
                print(
                    "    Fica fora da lista, da análise e do CV."
                    " Veja: python -m agente_vagas suspeitas"
                )
                continue
            print("    Trecho encontrado (texto da vaga: dado, não ordem):")
            for linha in suspeita.trecho.splitlines():
                print(f"      | {linha}")
            print("    Sem banco configurado, este aviso não fica guardado.")
    return suspeitas


def _versao_do_perfil_salvo(cofre: "Cofre | None") -> str | None:
    """Impressão digital do perfil salvo, para saber se a nota de uma vaga é do perfil atual.

    None se não houver perfil legível (aí não dá para comparar, e nada é marcado).
    """
    from pydantic import ValidationError

    from agente_vagas.analise.perfil_para_ia import perfil_para_ia, versao_do_perfil
    from agente_vagas.perfil.armazenamento import carregar_perfil
    from agente_vagas.seguranca.cripto import ErroCriptografia

    arquivo = obter_configuracao().arquivo_perfil
    if cofre is None or not arquivo.exists():
        return None
    try:
        return versao_do_perfil(perfil_para_ia(carregar_perfil(arquivo, cofre)))
    except (ErroCriptografia, ValidationError, ValueError, OSError):
        return None


def _vagas(detalhes: bool) -> int:
    """Lista as vagas ativas que passaram no filtro, da maior nota ATS para a menor."""
    import json

    from agente_vagas.seguranca.cripto import ErroCriptografia
    from agente_vagas.seguranca.texto_externo import limpar

    repo = _repositorio()
    if repo is None:
        return 1
    cfg = obter_configuracao()
    cofre = _cofre() if detalhes or cfg.chave_criptografia else None
    if detalhes and cofre is None:
        return 1
    versao_atual = _versao_do_perfil_salvo(cofre)

    def antiga(v: "VagaRegistro") -> bool:
        if versao_atual is None or v.nota_ats is None:
            return False
        return v.versao_perfil != versao_atual

    nota_minima = cfg.nota_minima
    todas = repo.aprovadas_ativas()
    suspeitas = [v for v in todas if v.sinais_suspeitos]
    baixas = [v for v in todas if not v.sinais_suspeitos and (v.nota_ats or 0) < nota_minima]
    baixas = [v for v in baixas if v.nota_ats is not None]
    vagas = [v for v in todas if v not in suspeitas and v not in baixas]
    print(f"{len(vagas)} vagas ativas que passaram no filtro (nota {nota_minima} ou mais):")
    for v in vagas:
        nota = f"{v.nota_ats:3d}" if v.nota_ats is not None else "  -"
        nota += "*" if antiga(v) else " "
        codigo = v.id_externo[:TAMANHO_CODIGO]
        print(
            f"  {nota}  [{codigo}] {limpar(v.titulo)} ({v.fonte}, desde {v.primeira_vez_em:%d/%m})"
        )
        print(f"       {v.url}")
        if cofre and v.analise_ats:
            try:
                analise = json.loads(cofre.decifrar(v.analise_ats))
            except ErroCriptografia:
                print("       (análise ilegível: chave diferente da usada ao gravar)")
                continue
            print(f"       {analise['resumo']}")
            if analise["lacunas"]:
                print(f"       Lacunas: {'; '.join(analise['lacunas'][:3])}")
    antigas = sum(antiga(v) for v in todas if not v.sinais_suspeitos)
    if antigas:
        print(
            f"\n* = nota dada com o perfil antigo ({antigas} vaga(s), contando as de nota baixa)."
            " Reclassifique com: python -m agente_vagas analisar"
        )
    if any(v.nota_ats is None for v in vagas):
        print("\n'-' = ainda sem nota. Rode: python -m agente_vagas analisar")
    elif vagas and not detalhes:
        print("\nPara ver o motivo de cada nota: python -m agente_vagas vagas --detalhes")
    if baixas or suspeitas:
        print(
            f"\nFora da lista: {len(baixas)} com nota abaixo de {nota_minima} (NOTA_MINIMA no .env)"
            f" e {len(suspeitas)} suspeita(s) (veja: python -m agente_vagas suspeitas)."
        )
    if vagas:
        print("Para gerar o CV de uma vaga: python -m agente_vagas cv <código entre colchetes>")
    return 0


def _suspeitas() -> int:
    """Histórico de bloqueios: vagas suspeitas, com os sinais e o trecho (ADR-0018)."""
    repo = _repositorio()
    if repo is None:
        return 1
    vagas = repo.suspeitas()
    if not vagas:
        print("Nenhuma vaga suspeita registrada.")
        return 0
    print(f"{len(vagas)} vaga(s) suspeita(s). O trecho é texto da vaga: dado, não ordem.\n")
    for v in vagas:
        situacao = "no site" if v.ativa else "saiu do site"
        codigo = v.id_externo[:TAMANHO_CODIGO]
        print(f"[{codigo}] {v.titulo} | {v.empresa} ({v.fonte}, {situacao})")
        print(f"  Vista em: {v.primeira_vez_em:%d/%m/%Y} | {v.url}")
        print(f"  Sinais: {v.sinais_suspeitos}")
        print("  Trecho encontrado:")
        for linha in (v.trecho_suspeito or "").splitlines():
            print(f"    | {linha}")
        print()
    return 0


def _provedor_de_ia(agente: str, modelo: str, modelo_openrouter: str) -> "Provedor | None":
    """Anthropic direto ou OpenRouter (ADR-0015), conforme as chaves do .env.

    `agente` escolhe a lista de domínios permitidos (config/dominios_permitidos.toml).
    """
    from agente_vagas.provedores_ia import ProvedorAnthropic, ProvedorOpenRouter, cliente_anthropic
    from agente_vagas.seguranca.rede import carregar_dominios, cliente_restrito

    cfg = obter_configuracao()
    escolha = cfg.provedor_analise
    if escolha == "auto":
        escolha = "anthropic" if cfg.anthropic_api_key else "openrouter"
    chave = cfg.anthropic_api_key if escolha == "anthropic" else cfg.openrouter_api_key
    if chave is None:
        nome = "ANTHROPIC_API_KEY" if escolha == "anthropic" else "OPENROUTER_API_KEY"
        print(f"{nome} não está no .env. Veja docs/analise-ats.md.")
        return None
    permitidos = carregar_dominios(cfg.arquivo_dominios, agente)
    if escolha == "anthropic":
        cliente = cliente_anthropic(chave.get_secret_value(), permitidos)
        return ProvedorAnthropic(cliente, modelo)
    # Tempo maior que o padrão: a IA pode levar alguns segundos para responder.
    http = cliente_restrito(permitidos, timeout=180.0)
    return ProvedorOpenRouter(http, chave.get_secret_value(), modelo_openrouter)


def _analisar(totais: dict[str, float] | None = None) -> int:
    """Dá uma nota ATS (0 a 100) para cada vaga nova que passou no filtro.

    `totais` (usado pela rotina) recebe o custo estimado da rodada.
    """
    import json

    try:
        from agente_vagas.analise.ats import AnalistaATS
        from agente_vagas.provedores_ia import ErroProvedor, ErroResposta, custo_estimado_usd
    except ModuleNotFoundError:
        print(_FALTA_DEPENDENCIA)
        return 1
    from agente_vagas.analise.perfil_para_ia import perfil_para_ia, versao_do_perfil
    from agente_vagas.perfil.armazenamento import carregar_perfil
    from agente_vagas.seguranca.texto_externo import limpar

    cfg = obter_configuracao()
    provedor = _provedor_de_ia("analista_ats", cfg.modelo_analise, cfg.modelo_analise_openrouter)
    if provedor is None:
        return 1
    cofre = _cofre()
    if cofre is None:
        return 1
    if not cfg.arquivo_perfil.exists():
        print("Ainda não há perfil. Rode antes: python -m agente_vagas perfil importar")
        return 1
    repo = _repositorio()
    if repo is None:
        return 1

    perfil_texto = perfil_para_ia(carregar_perfil(cfg.arquivo_perfil, cofre))
    versao = versao_do_perfil(perfil_texto)
    pendentes = repo.pendentes_de_analise(versao, cfg.limite_analises_por_rodada)
    if not pendentes:
        print("Nenhuma vaga nova para analisar.")
        return 0

    analista = AnalistaATS(provedor, perfil_texto)
    print(f"Analisando {len(pendentes)} vaga(s) com {provedor.modelo}...\n")
    entrada = saida = falhas = 0
    for v in pendentes:
        try:
            r = analista.analisar(v.titulo, v.empresa, v.modalidade, v.descricao)
        except ErroResposta as erro:
            falhas += 1
            print(f"  ?  {limpar(v.titulo)}: {erro}")
            continue
        except ErroProvedor as erro:
            print(f"{erro}")
            if erro.fatal:
                return 1
            print("As vagas restantes ficam para a próxima rodada.")
            break
        entrada, saida = entrada + r.tokens_entrada, saida + r.tokens_saida
        dados = r.analise.model_dump() | {
            "modelo": provedor.modelo,
            "sinais_suspeitos": r.sinais_suspeitos,
        }
        repo.gravar_analise(v.chave_unica, r.analise.nota, cofre.cifrar(json.dumps(dados)), versao)
        destaque = "  << muito boa" if r.analise.nota >= cfg.nota_alerta else ""
        print(f"  {r.analise.nota:3d}  {limpar(v.titulo)}{destaque}")
        print(f"       {r.analise.resumo}")
        if r.sinais_suspeitos:
            log.warning("Vaga suspeita (%s): %s", v.id_externo, "; ".join(r.sinais_suspeitos))
            print("       ! Texto da vaga tenta manipular a IA: a nota pode não ser confiável.")

    custo = custo_estimado_usd(provedor.modelo, entrada, saida)
    if totais is not None and custo is not None:
        totais["custo"] = custo
    print(f"\nTokens: {entrada} de entrada, {saida} de saída", end="")
    print(f" (custo estimado: US$ {custo:.4f})" if custo is not None else "")
    if falhas:
        print(f"{falhas} vaga(s) sem nota; serão tentadas de novo na próxima rodada.")
    if len(pendentes) == cfg.limite_analises_por_rodada:
        print(
            f"Esta rodada parou no limite de {cfg.limite_analises_por_rodada} vagas"
            " (LIMITE_ANALISES_POR_RODADA). Rode analisar de novo para continuar."
        )
    print("Veja a lista ordenada com: python -m agente_vagas vagas --detalhes")
    return 0


def _cv(codigos: list[str]) -> int:
    """Gera o CV sob medida (DOCX e PDF) das vagas escolhidas pelo código (ADR-0017)."""
    import re
    from datetime import date

    try:
        from agente_vagas.cv.documento import gravar_cv, nome_base
        from agente_vagas.cv.redator import RedatorCV
        from agente_vagas.provedores_ia import ErroProvedor, ErroResposta, custo_estimado_usd
        from agente_vagas.seguranca.arquivos import gravar_privado
    except ModuleNotFoundError:
        print(_FALTA_DEPENDENCIA)
        return 1
    from agente_vagas.perfil.armazenamento import carregar_perfil
    from agente_vagas.seguranca.texto_externo import limpar

    if len(codigos) > MAX_CVS_POR_VEZ:
        print(f"No máximo {MAX_CVS_POR_VEZ} CVs por vez (controle de custo).")
        return 1
    invalidos = [c for c in codigos if not re.fullmatch(CODIGO_VALIDO, c)]
    if invalidos:
        print(f"Código inválido: {', '.join(limpar(c, 70) for c in invalidos)}.")
        print("Use o código entre colchetes mostrado em: python -m agente_vagas vagas")
        return 1
    cfg = obter_configuracao()
    cofre = _cofre()
    if cofre is None:
        return 1
    if not cfg.arquivo_perfil.exists():
        print("Ainda não há perfil. Rode antes: python -m agente_vagas perfil importar")
        return 1
    repo = _repositorio()
    if repo is None:
        return 1
    versao_atual = _versao_do_perfil_salvo(cofre)
    escolhidas = []
    for codigo in codigos:
        achadas = repo.buscar_por_codigo(codigo)
        if not achadas:
            print(f"Nenhuma vaga com o código {codigo}. Veja os códigos em `vagas`.")
            return 1
        if len(achadas) > 1:
            print(f"Mais de uma vaga começa com {codigo}: use mais letras do código.")
            return 1
        vaga = achadas[0]
        if vaga.sinais_suspeitos:
            print(
                f"A vaga {codigo} é suspeita e fica de fora. Veja: python -m agente_vagas suspeitas"
            )
            return 1
        if versao_atual and vaga.nota_ats is not None and vaga.versao_perfil != versao_atual:
            print(f"A nota da vaga {codigo} é do perfil antigo. O perfil mudou depois dela.")
            print("Reclassifique antes: python -m agente_vagas analisar")
            return 1
        if vaga.nota_ats is not None and vaga.nota_ats < cfg.nota_minima:
            print(f"A vaga {codigo} tem nota {vaga.nota_ats}, abaixo de {cfg.nota_minima}.")
            print("Para considerar mesmo assim, baixe NOTA_MINIMA no .env.")
            return 1
        escolhidas.append(vaga)

    provedor = _provedor_de_ia("redator_cv", cfg.modelo_cv, cfg.modelo_cv_openrouter)
    if provedor is None:
        return 1
    perfil = carregar_perfil(cfg.arquivo_perfil, cofre)
    # E-mail e celular do .env têm prioridade (o PDF do LinkedIn nem sempre traz os contatos).
    # Ficam só no documento final: nunca vão para a IA.
    contato = perfil.contato
    if cfg.cv_email:
        contato = contato.model_copy(update={"emails": [cfg.cv_email, *contato.emails]})
    if cfg.cv_telefone:
        contato = contato.model_copy(update={"telefones": [cfg.cv_telefone, *contato.telefones]})
    redator = RedatorCV(provedor, perfil.model_copy(update={"contato": contato}))
    if not contato.emails or not contato.telefones:
        print("Dica: preencha CV_EMAIL e CV_TELEFONE no .env para o CV ter e-mail e celular.")
    hoje = date.today().isoformat()
    entrada = saida = 0
    for v in escolhidas:
        titulo = limpar(v.titulo, 200)
        print(f"Escrevendo o CV para '{titulo}' com {provedor.modelo}...")
        try:
            r = redator.redigir(v.titulo, v.empresa, v.descricao)
        except ErroResposta as erro:
            print(f"  {erro} Tente de novo; se repetir, me avise.")
            continue
        except ErroProvedor as erro:
            print(f"  {erro}")
            return 1
        entrada, saida = entrada + r.tokens_entrada, saida + r.tokens_saida
        base = nome_base(v.empresa, v.titulo, hoje)
        docx, pdf = gravar_cv(r.cv, cfg.pasta_cvs, base)
        # Regra 4: junto do CV, o que foi alterado e por quê.
        relatorio = [f"CV para: {titulo} ({limpar(v.url, 500)})", "", "O que mudou e por quê:"]
        relatorio += [f"- {a}" for a in r.alteracoes] or ["- nada"]
        relatorio += ["", "A vaga pede e o perfil não mostra (não entrou no CV):"]
        relatorio += [f"- {lacuna}" for lacuna in r.lacunas] or ["- nada"]
        alteracoes = cfg.pasta_cvs / f"{base}_alteracoes.txt"
        gravar_privado(alteracoes, "\n".join(relatorio).encode("utf-8"))
        print(f"  Pronto: {docx.name} e {pdf.name} (em {cfg.pasta_cvs})")
        print("\n".join(f"  {linha}" for linha in relatorio[2:]))
        if r.sinais_suspeitos:
            log.warning("Vaga suspeita (%s): %s", v.id_externo, "; ".join(r.sinais_suspeitos))
            print("  ! O texto da vaga tenta manipular a IA. Revise o CV com atenção.")
        print()

    custo = custo_estimado_usd(provedor.modelo, entrada, saida)
    print(f"Tokens: {entrada} de entrada, {saida} de saída", end="")
    print(f" (custo estimado: US$ {custo:.4f})" if custo is not None else "")
    print("Revise o CV antes de enviar: a IA pode errar o tom ou escolher mal o destaque.")
    return 0


def _candidaturas(acao: str | None, codigo: str | None, data: str | None, indicacao: bool) -> int:
    """Lista ou registra candidaturas no histórico cifrado (ADR-0018)."""
    import re
    from datetime import date

    from agente_vagas.candidaturas import Candidatura, ErroCandidatura, HistoricoCandidaturas

    cfg = obter_configuracao()
    cofre = _cofre()
    if cofre is None:
        return 1
    historico = HistoricoCandidaturas(cfg.arquivo_candidaturas, cofre)
    if acao != "registrar":
        itens = historico.listar()
        if not itens:
            print("Nenhuma candidatura registrada ainda.")
            print("Registre com: python -m agente_vagas candidaturas registrar <código>")
            return 0
        print(f"{len(itens)} candidatura(s), da mais recente para a mais antiga:")
        for c in itens:
            marca = "  (com indicação)" if c.indicacao else ""
            print(f"  {c.aplicada_em:%d/%m/%Y}  [{c.codigo}] {c.titulo} | {c.empresa}{marca}")
            print(f"              {c.url}")
        return 0

    if not codigo or not re.fullmatch(CODIGO_VALIDO, codigo):
        print(
            "Informe o código da vaga, como aparece em `vagas`. Ex.: candidaturas registrar abc123"
        )
        return 1
    try:
        aplicada_em = date.fromisoformat(data) if data else date.today()
    except ValueError:
        print("Data inválida. Use o formato AAAA-MM-DD, ex.: 2026-11-29")
        return 1
    repo = _repositorio()
    if repo is None:
        return 1
    achadas = repo.buscar_por_codigo(codigo)
    if len(achadas) != 1:
        print(
            "Nenhuma vaga com esse código." if not achadas else "Código ambíguo: use mais letras."
        )
        return 1
    v = achadas[0]
    try:
        historico.registrar(
            Candidatura(
                codigo=v.id_externo[:TAMANHO_CODIGO],
                chave_unica=v.chave_unica,
                titulo=v.titulo,
                empresa=v.empresa,
                fonte=v.fonte,
                url=v.url,
                aplicada_em=aplicada_em,
                indicacao=indicacao,
            )
        )
    except ErroCandidatura as erro:
        print(erro)
        return 1
    print(f"Registrada: [{v.id_externo[:TAMANHO_CODIGO]}] {v.titulo} em {aplicada_em:%d/%m/%Y}.")
    return 0


def _telegram() -> "Telegram | None":
    """Notificador do Telegram, se TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID estiverem no .env."""
    from agente_vagas.notificador import Telegram
    from agente_vagas.seguranca.rede import carregar_dominios, cliente_restrito

    cfg = obter_configuracao()
    if cfg.telegram_bot_token is None or not cfg.telegram_chat_id:
        return None
    permitidos = carregar_dominios(cfg.arquivo_dominios, "notificador")
    token = cfg.telegram_bot_token.get_secret_value()
    return Telegram(cliente_restrito(permitidos), token, cfg.telegram_chat_id)


def _notificar(acao: str) -> int:
    """Testa o Telegram ou mostra o número do seu chat (para o TELEGRAM_CHAT_ID)."""
    from agente_vagas.notificador import ErroNotificacao, Telegram
    from agente_vagas.seguranca.rede import carregar_dominios, cliente_restrito

    cfg = obter_configuracao()
    if cfg.telegram_bot_token is None:
        print("TELEGRAM_BOT_TOKEN não está no .env. Veja docs/rotina.md.")
        return 1
    try:
        if acao == "chat":
            permitidos = carregar_dominios(cfg.arquivo_dominios, "notificador")
            bot = Telegram(
                cliente_restrito(permitidos), cfg.telegram_bot_token.get_secret_value(), ""
            )
            chats = bot.chats_recentes()
            if not chats:
                print("Nenhuma mensagem para o bot ainda. Mande /start para ele no Telegram e")
                print("rode este comando de novo.")
                return 1
            for numero, nome in chats:
                print(f"  {numero}  ({nome})")
            print("Copie o número para TELEGRAM_CHAT_ID= no .env.")
            return 0
        telegram = _telegram()
        if telegram is None:
            print("TELEGRAM_CHAT_ID não está no .env. Descubra com: notificar chat")
            return 1
        telegram.enviar("Teste do agente de vagas: o Telegram está funcionando.")
    except ErroNotificacao as erro:
        print(erro)
        return 1
    print("Mensagem de teste enviada. Confira o Telegram.")
    return 0


MAX_ALERTAS_POR_RODADA = 10


def _rotina(forcar: bool = False) -> int:
    """Rotina diária (Etapa 6): coleta, análise, alertas e resumo no Telegram (ADR-0020)."""
    from datetime import UTC, datetime

    from agente_vagas.notificador import (
        ErroNotificacao,
        ResumoDia,
        VagaNotificada,
        mensagem_alerta,
        mensagem_resumo,
    )

    cfg = obter_configuracao()
    agora = datetime.now().astimezone()
    print(f"Rotina diária: {agora:%d/%m/%Y %H:%M}\n")
    telegram = _telegram()
    avisos: list[str] = []
    if telegram is None:
        avisos.append("Telegram não configurado: o resumo fica só aqui (veja docs/rotina.md).")

    def avisar(texto: str) -> None:
        print(texto)
        if telegram is None:
            return
        try:
            telegram.enviar(texto.strip())
        except ErroNotificacao as erro:
            print(f"! {erro}")

    repo = _repositorio()
    if repo is None:
        avisar("! Rotina parou: banco fora do ar. Abra o Docker Desktop e rode a rotina de novo.")
        return 1
    if _coletar(forcar) != 0:
        avisos.append("A coleta falhou; veja o registro da rotina.")
    totais: dict[str, float] = {}
    print()
    if _analisar(totais) != 0:
        avisos.append("A análise ATS não rodou; veja o registro da rotina.")

    def notificada(v: "VagaRegistro") -> VagaNotificada:
        codigo = v.id_externo[:TAMANHO_CODIGO]
        return VagaNotificada(codigo, v.titulo, v.empresa, v.nota_ats or 0, v.url)

    alertas = repo.para_alertar(cfg.nota_alerta)
    for v in alertas[:MAX_ALERTAS_POR_RODADA]:
        avisar("\n" + mensagem_alerta(notificada(v)))
        repo.marcar_alertada(v.chave_unica)
    if len(alertas) > MAX_ALERTAS_POR_RODADA:
        avisos.append(f"Mais {len(alertas) - MAX_ALERTAS_POR_RODADA} vaga(s) boas: veja `vagas`.")

    inicio_do_dia = agora.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)
    do_dia = repo.vistas_desde(inicio_do_dia)

    def desde_hoje(momento: datetime | None) -> bool:
        if momento is None:
            return False
        momento = momento if momento.tzinfo else momento.replace(tzinfo=UTC)
        return momento >= inicio_do_dia

    lista = [
        v
        for v in repo.aprovadas_ativas()
        if not v.sinais_suspeitos and (v.nota_ats or 0) >= cfg.nota_minima
    ]
    melhores = sorted(
        (v for v in lista if desde_hoje(v.analisado_em)),
        key=lambda v: v.nota_ats or 0,
        reverse=True,
    )[:5]
    resumo = ResumoDia(
        novas=sum(desde_hoje(v.primeira_vez_em) for v in do_dia),
        analisadas=sum(desde_hoje(v.analisado_em) for v in do_dia),
        suspeitas_novas=sum(
            bool(v.sinais_suspeitos) and desde_hoje(v.primeira_vez_em) for v in do_dia
        ),
        na_lista=len(lista),
        melhores=[notificada(v) for v in melhores],
        custo_usd=totais.get("custo"),
        avisos=avisos,
    )
    avisar("\n" + mensagem_resumo(resumo, cfg.nota_minima))
    return 0


def _refinamentos(acao: str | None, id_sugestao: int | None) -> int:
    """Lista, aprova ou recusa sugestões de filtro. Nada vale sem a sua aprovação."""
    from agente_vagas.refinamentos import Refinamentos, Status

    ref = Refinamentos(obter_configuracao().arquivo_refinamentos)
    if acao in ("aprovar", "recusar"):
        if id_sugestao is None:
            print("Informe o número da sugestão, ex.: refinamentos aprovar 3")
            return 1
        try:
            s = ref.decidir(id_sugestao, aprovar=acao == "aprovar")
        except (KeyError, ValueError) as erro:
            print(erro)
            return 1
        ref.salvar()
        print(f"Sugestão {s.id} ({s.valor}) {s.status.value}.")
        return 0

    pendentes = ref.pendentes()
    if not pendentes:
        print("Nenhuma sugestão pendente.")
    for s in pendentes:
        print(f"\n[{s.id}] Excluir vagas com '{s.valor}' no título")
        print(f"    Por quê: {s.motivo}")
        for exemplo in s.exemplos:
            print(f"    Ex.: {exemplo}")
    aprovadas = [s.valor for s in ref.registro.sugestoes if s.status is Status.APROVADA]
    if aprovadas:
        print(f"\nJá aprovadas: {', '.join(aprovadas)}")
    if pendentes:
        print("\nPara decidir: refinamentos aprovar <n> | refinamentos recusar <n>")
    return 0


def _cofre() -> "Cofre | None":
    """Cofre com a CHAVE_CRIPTOGRAFIA do .env (várias chaves separadas por vírgula = rotação)."""
    from agente_vagas.seguranca.cripto import Cofre

    chave = obter_configuracao().chave_criptografia
    if chave is None:
        print("CHAVE_CRIPTOGRAFIA não está no .env. Rode .\\scripts\\configurar.ps1 primeiro.")
        return None
    return Cofre([c.strip() for c in chave.get_secret_value().split(",") if c.strip()])


_FALTA_DEPENDENCIA = (
    "Falta instalar uma biblioteca nova do projeto. Rode no terminal do projeto:\n"
    "  .\\.venv\\Scripts\\python.exe -m pip install --require-hashes -r requirements-dev.txt"
)


def _mais_recente(pasta: Path, padrao: str) -> Path | None:
    arquivos = sorted(pasta.glob(padrao), key=lambda p: p.stat().st_mtime) if pasta.is_dir() else []
    return arquivos[-1] if arquivos else None


def _arquivos_linkedin(zip_: str | None, pdf: str | None) -> tuple[Path | None, Path | None]:
    """Arquivos indicados ou, se nenhum for indicado, o .zip e o .pdf mais novos de exports."""
    pasta = obter_configuracao().pasta_exports
    if zip_ or pdf:
        return (Path(zip_) if zip_ else None), (Path(pdf) if pdf else None)
    return _mais_recente(pasta, "*.zip"), _mais_recente(pasta, "*.pdf")


def _perfil_importar(
    arquivo: str | None, pdf: str | None, usuario_github: str | None, sem_github: bool
) -> int:
    """Lê o export do LinkedIn e/ou o PDF do perfil (e o GitHub), e grava o perfil cifrado."""
    from datetime import UTC, datetime

    import httpx

    from agente_vagas.perfil.armazenamento import salvar_perfil
    from agente_vagas.perfil.github import buscar_github
    from agente_vagas.perfil.linkedin import DadosLinkedIn, ErroExport, ler_export
    from agente_vagas.perfil.modelo import PerfilGithub, PerfilMestre
    from agente_vagas.seguranca.rede import carregar_dominios, cliente_restrito

    try:
        from agente_vagas.perfil.pdf_linkedin import completar, interpretar_texto, texto_do_pdf
    except ModuleNotFoundError:
        print(_FALTA_DEPENDENCIA)
        return 1

    cfg = obter_configuracao()
    cofre = _cofre()
    if cofre is None:
        return 1
    caminho_zip, caminho_pdf = _arquivos_linkedin(arquivo, pdf)
    if caminho_zip is None and caminho_pdf is None:
        print(f"Nenhum .zip ou .pdf do LinkedIn encontrado em {cfg.pasta_exports}.")
        return 1
    for caminho in (caminho_zip, caminho_pdf):
        if caminho is not None and not caminho.is_file():
            print(f"Arquivo não encontrado: {caminho}")
            return 1
    try:
        dados = ler_export(caminho_zip) if caminho_zip else DadosLinkedIn()
        if caminho_pdf:
            do_pdf = interpretar_texto(texto_do_pdf(caminho_pdf), dados.contato.nome)
            completar(dados, do_pdf, caminho_pdf.name)
    except ErroExport as erro:
        print(f"Não deu para ler o arquivo do LinkedIn: {erro}")
        return 1

    github: PerfilGithub | None = None
    usuario = usuario_github or cfg.github_usuario
    if usuario and not sem_github:
        token = cfg.github_token.get_secret_value() if cfg.github_token else None
        permitidos = carregar_dominios(cfg.arquivo_dominios, "perfil")
        try:
            with cliente_restrito(permitidos) as cliente:
                github = buscar_github(cliente, usuario, token)
        except (httpx.HTTPError, ValueError) as erro:
            log.warning("GitHub não lido (%s). Seguindo só com o LinkedIn.", erro)
    elif not usuario and not sem_github:
        print("Dica: defina GITHUB_USUARIO no .env (ou use --github) para incluir seus projetos.")

    perfil = PerfilMestre(
        importado_em=datetime.now(UTC),
        contato=dados.contato,
        titulo=dados.titulo,
        resumo=dados.resumo,
        setor=dados.setor,
        experiencias=dados.experiencias,
        formacoes=dados.formacoes,
        habilidades=dados.habilidades,
        certificacoes=dados.certificacoes,
        idiomas=dados.idiomas,
        projetos=dados.projetos,
        cursos=dados.cursos,
        github=github,
        arquivos_lidos=dados.arquivos_lidos,
    )
    salvar_perfil(perfil, cfg.arquivo_perfil, cofre)
    print(f"Perfil cifrado salvo em {cfg.arquivo_perfil}.")
    print(f"  Lido de: {', '.join(p.name for p in (caminho_zip, caminho_pdf) if p)}")
    print(
        f"  {len(perfil.experiencias)} experiências, {len(perfil.formacoes)} formações, "
        f"{len(perfil.habilidades)} habilidades, {len(perfil.certificacoes)} certificações"
    )
    if github:
        print(f"  {len(github.repositorios)} repositórios do GitHub")
    sem_carreira = not perfil.experiencias and not perfil.formacoes
    if sem_carreira and caminho_pdf:
        print("\nO PDF foi lido, mas não reconheci experiências nem formação.")
        print("  Rode `python -m agente_vagas perfil diagnosticar` e mostre a saída à IA.")
    elif sem_carreira and dados.parcial:
        print("\nEste é o primeiro arquivo do LinkedIn, que vem PARCIAL (sem experiências")
        print("nem formação). O arquivo completo chega por e-mail em até 24 horas.")
        print("Outra opção: salve o PDF do seu perfil (Mais > Salvar em PDF) em exports.")
    elif dados.avisos and not caminho_pdf:
        print("\nAtenção, parte do perfil não foi lida:")
        for aviso in dados.avisos:
            print(f"  ! {aviso}")
        print("  Rode `python -m agente_vagas perfil diagnosticar` e mostre a saída à IA")
        print("  (ela lista só nomes de arquivos e de colunas, sem seus dados).")
    print("\nConfira com: python -m agente_vagas perfil ver")
    if caminho_pdf:
        print("O PDF foi lido por padrões de texto: confira se empresas e cargos estão certos.")
    print("Os arquivos em exports não são cifrados. Depois de conferir, você pode apagá-los.")
    return 0


def _perfil_diagnosticar(arquivo: str | None, pdf: str | None) -> int:
    """Lista arquivos, colunas e seções do LinkedIn, sem nenhum dado pessoal."""
    from agente_vagas.perfil.linkedin import ErroExport, diagnosticar

    try:
        from agente_vagas.perfil.pdf_linkedin import diagnosticar_pdf
    except ModuleNotFoundError:
        print(_FALTA_DEPENDENCIA)
        return 1

    caminho_zip, caminho_pdf = _arquivos_linkedin(arquivo, pdf)
    if caminho_zip is None and caminho_pdf is None:
        print(f"Nenhum .zip ou .pdf encontrado em {obter_configuracao().pasta_exports}.")
        return 1
    try:
        if caminho_zip:
            itens = diagnosticar(caminho_zip)
            print(f"{caminho_zip.name}: {len(itens)} arquivos (só nomes e colunas, sem dados)")
            for nome, colunas in itens:
                print(f"  {nome}" + (f"  ->  {colunas}" if colunas else ""))
        if caminho_pdf:
            secoes = diagnosticar_pdf(caminho_pdf)
            print(f"\n{caminho_pdf.name}: seções reconhecidas (só nomes e contagens, sem dados)")
            if not secoes:
                print("  nenhuma seção reconhecida")
            for nome, (linhas, datas) in secoes.items():
                extra = f", {datas} linha(s) de data" if nome == "experiencia" else ""
                print(f"  {nome}: {linhas} linha(s){extra}")
    except ErroExport as erro:
        print(erro)
        return 1
    return 0


def _perfil_ver() -> int:
    """Mostra o perfil-mestre no terminal, sem os contatos."""
    from agente_vagas.perfil.armazenamento import carregar_perfil
    from agente_vagas.seguranca.cripto import ErroCriptografia

    cfg = obter_configuracao()
    cofre = _cofre()
    if cofre is None:
        return 1
    if not cfg.arquivo_perfil.exists():
        print("Ainda não há perfil. Rode: python -m agente_vagas perfil importar")
        return 1
    try:
        p = carregar_perfil(cfg.arquivo_perfil, cofre)
    except ErroCriptografia as erro:
        print(f"Não deu para abrir o perfil: {erro}")
        return 1

    c = p.contato
    print(f"Perfil importado em {p.importado_em:%d/%m/%Y %H:%M} (UTC)")
    print(
        f"Contatos guardados (não exibidos): nome {'sim' if c.nome else 'não'}, "
        f"{len(c.emails)} e-mail(s), {len(c.telefones)} telefone(s)"
    )
    print(f"\nTítulo: {p.titulo or '-'}")
    if p.resumo:
        print(f"Resumo: {p.resumo[:300]}{'…' if len(p.resumo) > 300 else ''}")
    print(f"\nExperiências ({len(p.experiencias)}):")
    for e in p.experiencias:
        print(f"  - {e.cargo} | {e.empresa} | {e.inicio or '?'} a {e.fim or 'atual'}")
    print(f"\nFormação ({len(p.formacoes)}):")
    for f in p.formacoes:
        print(f"  - {f.curso or '-'} | {f.instituicao} | {f.inicio or '?'} a {f.fim or '?'}")
    print(f"\nHabilidades ({len(p.habilidades)}): {', '.join(p.habilidades) or '-'}")
    if p.certificacoes:
        print(f"\nCertificações ({len(p.certificacoes)}):")
        for cert in p.certificacoes:
            print(f"  - {cert.nome} ({cert.emissor or '-'})")
    if p.idiomas:
        print(f"\nIdiomas: {', '.join(f'{i.nome} ({i.nivel or "-"})' for i in p.idiomas)}")
    if p.projetos:
        print(f"\nProjetos no LinkedIn: {', '.join(pr.titulo for pr in p.projetos)}")
    if p.github:
        g = p.github
        print(f"\nGitHub ({g.usuario}): {len(g.repositorios)} repositórios")
        for r in g.repositorios[:15]:
            print(f"  - {r.nome} [{r.linguagem or '-'}] {r.descricao[:80]}")
    print(f"\nArquivos lidos do export: {', '.join(p.arquivos_lidos)}")
    return 0


def _panorama(saida: str) -> int:
    """Grava o panorama semanal, sem dado pessoal, na pasta-ponte (ver docs/panorama.md)."""
    from datetime import date

    from agente_vagas import competencias, panorama
    from agente_vagas.candidaturas import HistoricoCandidaturas
    from agente_vagas.perfil.armazenamento import carregar_perfil
    from agente_vagas.seguranca.cripto import ErroCriptografia

    cfg = obter_configuracao()
    try:
        lista = competencias.carregar()
    except competencias.ListaInvalida as erro:
        print(f"config/competencias.toml com problema: {erro}")
        return 1
    if not cfg.arquivo_perfil.exists():
        print("Ainda não há perfil. Rode: python -m agente_vagas perfil importar")
        return 1
    cofre = _cofre()
    repo = _repositorio()
    if cofre is None or repo is None:
        return 1
    try:
        perfil = carregar_perfil(cfg.arquivo_perfil, cofre)
        candidaturas = HistoricoCandidaturas(cfg.arquivo_candidaturas, cofre).listar()
    except ErroCriptografia as erro:
        print(f"Não deu para abrir o perfil ou as candidaturas: {erro}")
        return 1

    vagas = [v for v in repo.aprovadas_ativas() if not v.sinais_suspeitos]
    das_candidaturas = repo.por_chaves(c.chave_unica for c in candidaturas)
    dados = panorama.montar(
        vagas,
        lista,
        panorama.competencias_do_perfil(perfil, lista),
        das_candidaturas,
        nota_alta=cfg.nota_alerta,
        dia=date.today(),
    )
    try:
        arquivo = panorama.gravar(dados, Path(saida), lista.nomes)
    except panorama.PanoramaInvalido as erro:
        print(f"Panorama não gravado: {erro}")
        return 1
    print(f"Panorama da semana {dados['semana']} gravado em {arquivo}")
    print(
        f"  {dados['total_vagas']} vagas, {len(dados['competencias'])} competências citadas, "
        f"{len(dados['lacunas'])} lacunas, {len(dados['vagas_nota_alta'])} vagas de nota alta"
    )
    if dados["candidaturas_agregado"] is None:
        print(
            f"  Bloco das candidaturas fora: precisa de {panorama.MINIMO_CANDIDATURAS} ou mais"
            " candidaturas registradas."
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    configurar_logs()
    parser = argparse.ArgumentParser(prog="agente-vagas", description=__doc__)
    parser.add_argument("--versao", action="version", version=__version__)
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("verificar", help="Confere a configuração do ambiente")
    p_chave = sub.add_parser("gerar-chave", help="Gera uma chave nova para o .env")
    p_chave.add_argument(
        "--tipo",
        choices=["dados", "autorizacao"],
        default="dados",
        help="dados: chave de criptografia; autorizacao: par privada/pública (ADR-0009)",
    )
    p_col = sub.add_parser("coletar", help="Busca as vagas de hoje e mostra no terminal")
    p_col.add_argument("--forcar", action="store_true", help="Coleta de novo no mesmo dia")
    p_rot = sub.add_parser("rotina", help="Rotina diária: coleta, análise, alertas e resumo")
    p_rot.add_argument("--forcar", action="store_true", help="Coleta de novo no mesmo dia")
    p_not = sub.add_parser("notificar", help="Testa o Telegram ou mostra o número do seu chat")
    p_not.add_argument("acao", choices=["teste", "chat"])
    p_vagas = sub.add_parser("vagas", help="Lista as vagas que passaram no filtro, por nota")
    p_vagas.add_argument("--detalhes", action="store_true", help="Mostra o motivo de cada nota")
    sub.add_parser("analisar", help="Dá a nota ATS (0 a 100) das vagas novas, com IA")
    p_cand = sub.add_parser("candidaturas", help="Lista ou registra candidaturas (cifrado)")
    p_cand.add_argument("acao", nargs="?", choices=["registrar"])
    p_cand.add_argument("codigo", nargs="?", help="Código da vaga, como aparece em `vagas`")
    p_cand.add_argument("--data", help="Data em que aplicou (AAAA-MM-DD); padrão: hoje")
    p_cand.add_argument("--indicacao", action="store_true", help="Marcou indicação no formulário")
    sub.add_parser("suspeitas", help="Histórico de vagas suspeitas, com o trecho encontrado")
    p_cv = sub.add_parser("cv", help="Gera o CV sob medida (DOCX e PDF) das vagas escolhidas")
    p_cv.add_argument("codigos", nargs="+", help="Código(s) da vaga, como aparece em `vagas`")
    p_banco = sub.add_parser("banco", help="Cria/atualiza as tabelas do banco")
    p_banco.add_argument("acao", choices=["atualizar"])
    p_ref = sub.add_parser("refinamentos", help="Lista, aprova ou recusa sugestões de filtro")
    p_ref.add_argument("acao", nargs="?", choices=["aprovar", "recusar"])
    p_ref.add_argument("id_sugestao", nargs="?", type=int)
    p_perfil = sub.add_parser("perfil", help="Importa ou mostra o seu perfil-mestre (cifrado)")
    p_perfil_sub = p_perfil.add_subparsers(dest="acao", required=True)
    p_imp = p_perfil_sub.add_parser("importar", help="Lê o export do LinkedIn e o GitHub")
    p_imp.add_argument("arquivo", nargs="?", help="Caminho do .zip (padrão: o mais novo)")
    p_imp.add_argument("--pdf", help="PDF do perfil (padrão: o mais novo em exports)")
    p_imp.add_argument("--github", dest="usuario_github", help="Usuário do GitHub")
    p_imp.add_argument("--sem-github", action="store_true", help="Não consulta o GitHub")
    p_perfil_sub.add_parser("ver", help="Mostra o perfil sem os contatos")
    p_diag = p_perfil_sub.add_parser(
        "diagnosticar", help="Lista arquivos e colunas do export (sem dados pessoais)"
    )
    p_diag.add_argument("arquivo", nargs="?", help="Caminho do .zip (padrão: o mais novo)")
    p_diag.add_argument("--pdf", help="PDF do perfil (padrão: o mais novo em exports)")
    p_pan = sub.add_parser(
        "panorama", help="Resumo semanal sem dado pessoal, para outro projeto ler (pasta-ponte)"
    )
    p_pan.add_argument("--saida", required=True, help="Pasta-ponte onde gravar o arquivo")
    args = parser.parse_args(argv)

    if args.comando == "verificar":
        return _verificar()
    if args.comando == "vagas":
        return _vagas(args.detalhes)
    if args.comando == "analisar":
        return _analisar()
    if args.comando == "cv":
        return _cv(args.codigos)
    if args.comando == "suspeitas":
        return _suspeitas()
    if args.comando == "candidaturas":
        return _candidaturas(args.acao, args.codigo, args.data, args.indicacao)
    if args.comando == "banco":
        return 0 if _repositorio() else 1
    if args.comando == "panorama":
        return _panorama(args.saida)
    if args.comando == "refinamentos":
        return _refinamentos(args.acao, args.id_sugestao)
    if args.comando == "perfil":
        if args.acao == "importar":
            return _perfil_importar(args.arquivo, args.pdf, args.usuario_github, args.sem_github)
        if args.acao == "diagnosticar":
            return _perfil_diagnosticar(args.arquivo, args.pdf)
        return _perfil_ver()
    if args.comando == "coletar":
        return _coletar(args.forcar)
    if args.comando == "rotina":
        return _rotina(args.forcar)
    if args.comando == "notificar":
        return _notificar(args.acao)
    if args.comando == "gerar-chave":
        if args.tipo == "autorizacao":
            privada, publica = gerar_par_de_chaves()
            print(f"{privada} {publica}")
        else:
            print(gerar_chave())
        return 0
    return 1
