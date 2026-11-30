# Imagem para rodar os agentes isolados (Etapa 6). Usuário sem root.
# Versão exata + digest (ADR-0016); o Dependabot propõe atualizações semanais.
FROM python:3.13.18-slim-trixie@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN useradd --create-home --uid 10001 agente
WORKDIR /app
# Dependências com versão e hash travados (ADR-0009): um pacote adulterado no PyPI
# tem outro hash e a instalação falha em vez de instalar código desconhecido.
COPY requirements.txt ./
RUN pip install --require-hashes -r requirements.txt
COPY pyproject.toml README.md ./
COPY src ./src
COPY config ./config
RUN pip install --no-deps --no-build-isolation .
USER agente
ENTRYPOINT ["python", "-m", "agente_vagas"]
CMD ["verificar"]
