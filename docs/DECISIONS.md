<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Registro de decisões técnicas</h3>

###

## 2026-11-02 — núcleo do primeiro protótipo em Python

O ambiente disponível tem Python 3.12, mas não possui Rust/Cargo. Python reduz atrito para entregar e verificar parser, CLI e coordenação no primeiro corte sem downloads adicionais. É uma decisão provisória para validar o formato e a experiência; Rust continua candidato para runtime endurecido. A escolha final requer protótipos comparativos, incluindo isolamento e gerenciamento de processos.

## 2026-11-02 — execução por subprocessos com protocolo JSON inicial

Subprocessos preservam toolchains e runtimes originais. JSON por stdin/stdout dá uma fronteira simples de inspeção e teste. Isso é infraestrutura conhecida, não uma inovação atribuída ao Clip K. Sem streaming, tipos compostos versionados ou provas de compatibilidade nesta etapa.

## 2026-11-02 — ligações explícitas no formato inicial

O produto visiona descoberta automática, mas o primeiro parser aceita apenas conexões declaradas. Uma sugestão heurística incorreta poderia executar comportamento inesperado; primeiro serão definidos evidência, incerteza e revisão humana. A análise automática futura deve produzir sugestões rastreáveis, não afirmações sem suporte.

## 2026-11-02 — extensão `.clipk` com gramática de linhas

Usar gramática legível e identificador de versão explícito evita que o formato seja apenas JSON/TOML renomeado. A versão 1 é deliberadamente pequena e ainda não oferece migração.

## 2026-11-02 — compatibilidade é módulo separado de migração

O código-fonte permanece intocado. Um módulo pode encaminhar instruções quando o destino já aceita o subconjunto ou adaptar em memória quando houver regras verificadas; gerar nova fonte pertence ao fluxo de migração. O adaptador PostgreSQL → MySQL aceita SELECT candidato, bloqueia escrita/DDL e remove `LIMIT ALL` sem `OFFSET`/`FETCH` somente na cópia enviada ao destino. Não promete suporte universal nem equivalência semântica.
