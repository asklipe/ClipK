<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Matriz de compatibilidade verificada</h3>

###

| Linguagem | Reconhecimento | Sintaxe | Semântica | Comportamento | Integração | Execução | Testes |
|---|---|---|---|---|---|---|---|
| Python | Extensão e manifesto | Não | Não | Não extraído | Entry point embutido ou processo JSON | Validada como produtor e consumidor | Pipeline Python → Node.js → Python executado; fontes preservadas |
| JavaScript/CommonJS (Node.js) | Extensão e manifesto | Não | Não | Não extraído | Entry point embutido via Node ou processo JSON | Validada como componente intermediário | Pipeline real passou com entrada 42 e saída 43; fontes preservadas |
| Rust | Extensão e manifesto | Não | Não | Não extraído | Cargo + JSON por stdout/stdin declarados no exemplo | Não executada: Rust/Cargo ausente no ambiente | Plano validado, integração pendente |
| PowerShell | `.ps1` e manifesto | AST limitado a funções top-level | Não | Nomes de parâmetros apenas | `command` + JSON por stdin/stdout; sem entrypoint embutido | Pipeline Python → PowerShell → Python executado neste host | Parser AST sem executar o script; valor 42 entrou no PowerShell, 43 foi validado em Python; fontes preservadas |
| Qualquer outro runtime executável | Extensão se catalogada ou declaração no manifesto | A cargo de ferramenta externa | A cargo de ferramenta externa | Não extraído pelo Clip K | `command` configurado pelo projeto e protocolo JSON v1 | Possível quando toolchain e wrapper estão instalados; sem suporte automático declarado | Cada combinação requer seu próprio teste |

Declarar uma linguagem no manifesto não significa suporte geral. `command` permite invocar executáveis de outras linguagens pelo protocolo JSON se o usuário tiver configurado o runtime; não instala toolchains nem valida a integração. A descoberta estática cobre funções top-level Python, um padrão lexical de export CommonJS e funções top-level PowerShell quando o host de parser está instalado. Sugestões de ligação e rascunhos continuam limitados a anotações Python e grafos simples; não há análise semântica.

## Módulo de dialeto SQL

`clipk.compat` mantém um catálogo explícito de módulos instalados, listado por `clipk compat modules` e usado pelo seletor da UI. O catálogo é uma interface de seleção e despacho; não implica que pares não listados tenham adaptador. Há dois sentidos compilados pelo SQLGlot: `mysql-to-postgresql` e `postgresql-to-mysql`.

| Origem → destino | Análise | Adaptação | Execução | Evidência |
|---|---|---|---|---|
| MySQL → PostgreSQL | Parser AST com erro imediato para SQL malformado | Gera SQL PostgreSQL em memória; bloqueia construções que o gerador reporta como não suportadas | psycopg opcional; credenciais por ambiente; SSL `verify-full` por padrão; sem servidor real validado | Testes convertem `IFNULL`, `LIMIT`, DDL e INSERT; tradução sintática não prova equivalência semântica |
| PostgreSQL → MySQL | Parser AST com erro imediato para SQL malformado | Gera SQL MySQL em memória; bloqueia construções que o gerador reporta como não suportadas | PyMySQL opcional; credenciais por ambiente; TLS com certificado e hostname verificados; sem servidor real validado | O executor atual usa AST; testes do lexer continuam cobrindo apenas o helper legado |

Resultados tabulares são limitados a 1.000 linhas por instrução e informam `rows_truncated` quando houver mais. O compilador aceita até 10 MB de SQL por operação; ainda não migra banco completo em streaming, transfere dados em massa ou valida comportamento em servidores reais.
