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

O código-fonte permanece intocado. Um módulo pode encaminhar instruções quando o destino já aceita o subconjunto ou adaptar em memória quando houver regras verificadas; gerar nova fonte pertence ao fluxo de migração. A implementação atual compila SQL AST nos dois sentidos explícitos MySQL ↔ PostgreSQL e bloqueia erro reportado pelo parser/gerador. A análise não prova equivalência semântica nem aceitação no servidor; não promete suporte universal.

## 2026-12-16 — Clip K como remendo/compilador na fronteira de execução

O objetivo do produto é deixar a pessoa usar sintaxe de origem sobre um destino diferente por meio de compilação/adaptação do Clip K, preservando os arquivos originais. `.clipk` é uma especificação lateral do remendo aplicada sobre um projeto Git existente; não exige renomear arquivos fonte ou converter o repositório inteiro. Configuração funcional, regras e versões de adapters precisam ser versionáveis e revisáveis no Git; segredos ficam fora do repositório.

O escopo de implementação começa por pares explícitos, com MySQL → PostgreSQL como prioridade declarada pelo proprietário. Traduzir consultas não basta para migração de banco inteiro: schema, dependências, tipos e dados também exigem conversão e validação. A v1 compila arquivos SQL de até 10 MB por operação e executa SQL gerado no banco de destino após aprovação. Migração de dados em massa, streaming, rotinas/triggers e validação com servidores reais ainda não fazem parte do produto entregue.
