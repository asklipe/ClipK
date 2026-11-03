<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Engenharia poliglota e compatibilidade de dialetos</h3>

###

Protótipo 0.1 do produto `<Clip K>`. Ele valida um grafo declarado em `.clipk` e coordena programas existentes como subprocessos com entrada e saída JSON. A coordenação, validação do grafo, conferência dos tipos declarados, limites e política de aprovação são código do Clip K; JSON/stdin/stdout e os toolchains são infraestrutura convencional.

## Rodar a prova poliglota Python → Node.js → Python

Requer Python 3.11+ e Node.js. No Windows, execute no PowerShell:

```powershell
py -m pip install -e .
clipk-desktop
```

```powershell
clipk inspect examples/python-node-python
clipk discover examples/python-node-python
clipk plan examples/python-node-python
clipk run examples/python-node-python --approve-execution
```

O fluxo executa entrypoints declarados diretamente nos arquivos: um produtor Python, uma função JavaScript CommonJS em Node.js e um validador Python. O Clip K passa dados JSON entre processos, envia logs para stderr e preserva os arquivos originais; o exemplo não exige wrappers de protocolo.

`clipk discover <pasta>` faz descoberta estática limitada: Python via AST, exports CommonJS por padrão lexical e funções PowerShell via parser AST nativo quando `powershell.exe` ou `pwsh` está instalado. O parser PowerShell não executa os scripts e não fornece adapter de entrypoint. Quando anotações Python de retorno e do único parâmetro coincidem textualmente, o Clip K apresenta uma sugestão revisável. A descoberta não importa nem executa código e nunca aplica a sugestão automaticamente.

`clipk scaffold <pasta>` transforma sugestões elegíveis em `clipk.project.draft`, um manifesto comum que pode ser revisado com `clipk plan`. A UI tem a ação **Create manifest draft**. Nesta versão, o rascunho só conecta funções Python síncronas com assinaturas simples, tipos anotados exatamente iguais e um caminho iniciado por uma função sem parâmetros. O comando se recusa a sobrescrever arquivos e mantém os caminhos de fonte dentro da pasta analisada. Anotações são evidência fraca: revise serialização JSON, efeitos colaterais e comportamento antes de aprovar a execução.

Fluxo mínimo para experimentar o rascunho tipado incluído:

```powershell
clipk scaffold examples/typed-draft
clipk plan examples/typed-draft/clipk.project.draft
clipk run examples/typed-draft/clipk.project.draft --approve-execution
```

Para iniciar a interface desktop, execute `clipk-desktop`. Ela usa Tkinter e inclui inventário, plano/execução de projeto e o editor PostgreSQL → MySQL. A execução SQL requer o extra PyMySQL e as variáveis de ambiente descritas mais abaixo. O adaptador exige validação TLS do certificado e do hostname; use `CLIPK_MYSQL_SSL_CA` se o servidor depender de uma autoridade certificadora privada. [Parâmetros TLS do PyMySQL](https://github.com/PyMySQL/PyMySQL/blob/main/pymysql/connections.py).

O exemplo Rust → Python fica em `examples/rust-python`; requer Rust/Cargo e ainda não foi executado neste ambiente.

```powershell
clipk inspect examples/rust-python
clipk plan examples/rust-python
```

O exemplo `examples/python-powershell-python` usa somente o protocolo JSON genérico para integrar processos Python e Windows PowerShell sem SDK Clip K:

```powershell
clipk doctor examples/python-powershell-python
clipk plan examples/python-powershell-python
clipk run examples/python-powershell-python --approve-execution
```

`doctor` faz apenas resolução de caminhos e `PATH`; não inicia ferramentas nem código do projeto, e não comprova versões, bibliotecas ou compatibilidade semântica. A mesma verificação está disponível no Workspace desktop.

`run` requer confirmação interativa ou a opção explícita `--approve-execution`. Inspecione primeiro projetos não confiáveis; o protótipo não é sandbox e executa com os privilégios do usuário. O runtime não usa shell, aplica timeout e rejeita saída grande após captura; isso não substitui limites de recursos ou isolamento de sistema operacional.

O manifesto `.clipk` é uma linguagem textual própria, versionada pela primeira linha (`clipk 1`), com declarações de projeto, componentes, contratos e conexões. A implementação atual aceita apenas grafos acíclicos, uma entrada por componente e portas `result -> value`. Os tipos são rótulos declarados e igualdade de rótulos não equivale a prova semântica.

## Compatibilidade demonstrada nesta etapa

- Python: execução de subprocesso configurada e validada nos dois lados do pipeline Python → Node.js → Python.
- JavaScript/Node.js: runtime Node chamado como subprocesso e validado no pipeline real.
- Rust: adaptador por `cargo run` declarado no exemplo; exige Cargo e ainda não foi executado neste ambiente.
- PowerShell: componente externo `command` com JSON por stdin/stdout; pipeline Python → PowerShell → Python executado neste host Windows.
- Outras linguagens: podem ser descritas como `command`, mas não há adaptadores ou compatibilidade validada.

O formato não contém uma lista fechada de linguagens: um projeto pode declarar qualquer executor instalado por meio de `command` e do protocolo JSON. Isso oferece um ponto de extensão, não suporte automático; descoberta, toolchain, parsing, contratos e testes ainda precisam ser implementados ou configurados para cada linguagem e versão.

`clipk inspect` também inventaria arquivos e reconhece 30+ extensões comuns. Esse estágio é somente identificação por extensão; não representa análise sintática ou semântica.

## Identidade interna inicial

- **Prism**: inventário de arquivos e linguagens (ainda limitado ao manifesto).
- **Weave**: grafo explícito de componentes e contratos (implementado em `clipk.project`).
- **Pulse**: execução ordenada e registro de resultados (`clipk.engine`).
- **Shield**: política de aprovação, caminhos contidos, sem shell, timeout e limites de saída (defesa parcial; não é sandbox).
- **Forge**: geração de adaptadores não implementada.
- **Atlas**: catálogo de toolchains não implementado.
- **Trace**: tracing e diagnósticos detalhados não implementados.

Esses nomes identificam responsabilidades em evolução, não produtos completos.

## Compatibilidade de dialetos (experimental)

O produto separa integração poliglota de compatibilidade de dialeto. A fonte original permanece intacta; um módulo pode encaminhar SQL que o destino já aceita ou adaptar em memória recursos com mapeamentos verificados. Veja [`docs/PRODUCT_VISION.md`](docs/PRODUCT_VISION.md).

```powershell
clipk compat modules
clipk compat analyze --from postgresql --to mysql query.sql
clipk compat run --from postgresql --to mysql query.sql --approve-execution
clipk compat analyze --from postgresql --to mysql examples/sql-compat/limit-all.sql
```

O CLI e a UI selecionam módulos do catálogo instalado. Hoje há somente `postgresql-to-mysql`; o catálogo informa modo e cobertura de cada par, e pares ausentes são recusados.

O módulo PostgreSQL → MySQL bloqueia recursos incompatíveis conhecidos e aceita somente `SELECT` candidato. Há uma regra de adaptação em memória: `LIMIT ALL` sem `OFFSET`/`FETCH` é removido, pois equivale a não limitar o resultado. A instrução e o arquivo de origem permanecem intactos; o destino recebe uma cópia adaptada. Escrita e DDL são bloqueados. `candidate` não prova equivalência semântica, e a conexão com servidor MySQL ainda não foi testada neste ambiente.

### Configurar conexão MySQL

Instale o driver opcional com `py -m pip install -e ".[mysql]"`. Configure estas variáveis no ambiente do processo que iniciará o Clip K:

- `CLIPK_MYSQL_HOST`, `CLIPK_MYSQL_USER` e `CLIPK_MYSQL_DATABASE` são obrigatórias.
- `CLIPK_MYSQL_PASSWORD` é opcional se a conta não tiver senha; não a coloque no manifesto, no repositório ou em issue.
- `CLIPK_MYSQL_PORT` é opcional e usa `3306` por padrão.
- `CLIPK_MYSQL_SSL_CA` é opcional para servidores com uma autoridade certificadora privada.

O adaptador não grava credenciais. TLS valida certificado e identidade do servidor. Mesmo SELECTs candidatos devem ser revisados: a análise lexical não detecta todos os efeitos colaterais.

## Instalar em ambiente de desenvolvimento

Depois de instalar o pacote com `py -m pip install -e .`, os comandos `clipk` e `clipk-desktop` ficam disponíveis. Sem instalar entry points, use `py -m clipk.cli` e `py -m clipk.desktop` na raiz do projeto.

## Testes

```powershell
py -m compileall -q clipk tests examples
py -m unittest discover -s tests -v
py -m clipk.cli compat analyze --from postgresql --to mysql examples/sql-compat/limit-all.sql
```

O workflow GitHub Actions executa as verificações em Windows com Python 3.12, Node.js 22 e Windows PowerShell. A suíte não acessa um MySQL real; a execução do driver SQL usa mocks.

## Colaboração e estado do GitHub

- Veja [como contribuir](CONTRIBUTING.md), [política de segurança](SECURITY.md), [backlog proposto de issues](docs/ISSUE_BACKLOG.md), [problemas conhecidos](docs/KNOWN_ISSUES.md) e [histórico](CHANGELOG.md).
- O backlog contém propostas locais, não issues já criadas no GitHub.
- Este projeto ainda não tem uma licença escolhida. Antes de distribuir publicamente, o proprietário deve decidir e adicionar o arquivo de licença adequado.
