<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Etapas implementadas e próximos trabalhos</h3>

###

## Etapa inicial — concluída parcialmente

- Pesquisa comparativa inicial documentada em `RESEARCH.md`.
- Proposta inicial de nomenclatura registrada em `NAMING.md`.
- Arquitetura e decisão provisória do núcleo documentadas em `ARCHITECTURE.md` e `DECISIONS.md`.
- Formato `.clipk` versão 1 parser/validador implementado.
- Grafo acíclico e verificação de tipos nominais implementados.
- Scanner conservador de extensões implementado.
- CLI `inspect`, `plan`, `run` implementada.
- Runtime subprocesso com confirmação, `shell=False`, timeout, ambiente reduzido e limite de saída implementado.
- Pipeline Python executado localmente; integração Rust/Python permanece pendente por ausência de Rust/Cargo.

## Próximos trabalhos

1. Instalar/configurar toolchain Rust em ambiente de desenvolvimento e validar o fluxo Rust → Python.
2. Testar limite de timeout, saída excessiva, processo com falha e entrada JSON malformada.
3. Definir schema de valores estruturados e proveniência de evidências para cada ligação.
4. Adicionar análise estática limitada de Rust e Python, sem inferência por nome isolado.
5. Endurecer o runtime com isolamento OS; a aprovação atual não constitui sandbox.
6. Projetar a aplicação desktop após estabilizar o contrato do núcleo.

## Verificação desta etapa

12 testes unitários executados; resultado atual: aprovados. A execução Python está validada. A execução Rust não foi validada neste host; Cargo não está instalado.

## Escopo ampliado pelo proprietário do produto

- Além de coordenar componentes de diversas linguagens, o Clip K tem módulos incrementais de compatibilidade origem → destino, preservando a fonte.
- Compatibilidade sem conversão da fonte só funciona quando o destino já aceita a sintaxe e semântica ou quando um adaptador as implementa na fronteira/runtime.
- O primeiro vertical slice é PostgreSQL → MySQL, com pass-through conservador e uma adaptação exata em memória para `LIMIT ALL` sem `OFFSET`/`FETCH`. Outras transformações continuam pendentes.
- O pass-through e a adaptação foram verificados com driver simulado, não com servidor real.
- O módulo SQL bloqueia escrita/DDL e aceita somente `SELECT` candidato até existir parser e testes por versão.
- Estado atualizado: 12 testes unitários passaram; o teste do pass-through usa driver simulado.
- Native Tkinter desktop shell added with workspace inventory/project plan/run and paste/open SQL compatibility flow. It was instantiated successfully in this environment; screenshot-based visual review remains pending.

## Verificação mais recente

16 testes unitários passaram, incluindo criação da janela Tkinter, invalidação de análise após edição do SQL e integração real Python → Node.js → Python. `compileall` passou. Nenhum servidor MySQL foi acessado; a UI não foi revisada por captura visual porque sua janela não apareceu na superfície de automação disponível.

## Nova evidência (2026-11-03)

- Pipeline Python → Node.js → Python executado: valor 42 entrou no processo JavaScript e 43 chegou ao validador Python.
- A conexão MySQL agora exige verificação do certificado TLS e da identidade do servidor; PyMySQL é dependência opcional no extra `mysql`.
- Protocolo de subprocesso JSON v1 especificado em `COMPONENT_PROTOCOL.md`, com limites e requisitos do adaptador explícitos.
- Adaptadores `entrypoint` embutidos adicionados para Python e JavaScript/CommonJS; exemplo chama funções dos arquivos originais sem command-wrapper e testes comparam bytes da fonte antes/depois.
- `clipk discover` e botão desktop de descoberta estática adicionados para Python AST e exports CommonJS; teste sentinel comprova que descoberta não executa código.

## Verificação da descoberta

18 testes unitários passaram. `clipk discover examples/python-node-python` encontrou as três funções/exportadas com linha e evidência; declarou `executed_code=false` e `connections_created=false`. O teste com sentinel confirmou que análise Python via AST não executa o escopo do módulo.
- Verificação atual: 19 testes passam. A descoberta foi exercitada pela CLI no exemplo poliglota, com três símbolos encontrados, nenhum código executado e nenhuma ligação criada.
- Verificação atual: 20 testes passaram. Sugestões de conexão são geradas somente para igualdade textual entre tipo de retorno e parâmetro único anotado em Python; permanecem sem aplicar. O exemplo poliglota atual não tem anotações e retorna zero sugestões.

## Etapa incremental — rascunhos revisáveis (2026-11-03)

- `clipk scaffold <pasta>` e a ação **Create manifest draft** geram um manifesto `.clipk` a partir de sugestões estáticas elegíveis. A gravação é exclusiva e recusa sobrescrita; fontes não são modificadas.
- O scaffold aceita apenas funções Python síncronas com assinatura suportada pelo adaptador atual, anotações textuais iguais, no máximo um predecessor e caminho acíclico iniciado por função sem parâmetros. O manifesto gerado é analisado pelo mesmo validador antes de ser salvo.
- Foi adicionado `examples/typed-draft/components.py` com valores JSON e três etapas. O teste percorre descoberta → scaffold → plano → execução pela CLI em uma cópia temporária do exemplo.
- `input none` chama entrypoints embutidos sem argumentos; `command` mantém o envelope JSON com `input: null`. O exemplo Python → Node → Python foi alinhado ao contrato.
- Catálogo de módulos de compatibilidade adicionado. `clipk compat modules` e o seletor desktop mostram os pares instalados e despacham para o analisador/executor registrado; atualmente só PostgreSQL → MySQL está disponível.
- Saída `print()` durante a inicialização de entrypoint Python é redirecionada para `stderr`, protegendo a resposta JSON do protocolo.
- Logotipo fornecido pelo usuário integrado ao cabeçalho do desktop como recurso empacotado, com fallback textual.
- PowerShell reconhecido por `.ps1`; exemplo externo Python → PowerShell → Python troca JSON pelo protocolo `command` sem instalar SDK no código-fonte.
- `clipk doctor` e botão **Check toolchains** fazem pré-voo read-only dos executáveis, retornam status estruturado e não iniciam código do projeto.
- CLI configura saída UTF-8 no Windows; `python -m clipk.cli compat modules` foi executado e imprimiu o rótulo `PostgreSQL → MySQL` sem erro de code page.
- A UI cancela seu callback periódico ao destruir a janela, removendo aviso de Tcl nos testes.
- Verificação desta etapa: `compileall` e 31 testes unitários passaram; geração, validação, recusa de sobrescrita, preservação dos bytes da fonte, execução do pipeline tipado, chamadas sem argumentos em Python/Node, catálogo de módulos, pré-voo sem execução, pipeline Python → Node → Python e integração Python → PowerShell → Python foram exercitados. Python 3.12, Node.js e Windows PowerShell estão disponíveis; Cargo/Rust, PHP, GCC/G++ e javac não foram encontrados; o host tem o comando `dotnet`, mas não tem SDK .NET. A compatibilidade SQL continua pass-through restrito; nenhuma equivalência geral entre PostgreSQL e MySQL é afirmada.

## Próximos trabalhos

1. Ampliar o módulo de compatibilidade com parsers e regras em memória versionadas para um subconjunto SQL definido, com testes de equivalência por versão e sem salvar transformações sobre a fonte.
2. Definir contratos de dados verificáveis (JSON Schema ou equivalente), efeitos colaterais e evidências de execução para sugerir conexões com mais precisão.
3. Adicionar suporte por adapters para mais linguagens e assinatura de ferramentas; implementar descoberta só após escolher parsers confiáveis.
4. Projetar isolamento OS e limites de recursos antes de executar projetos externos com segurança.
5. Evoluir o desktop para visualização de relações, logs, dependências, configuração e execução/testes por componente.

## Etapa incremental — descoberta estática PowerShell

- `clipk discover` reconhece funções declaradas no escopo do script usando a API de parser AST de `powershell.exe` ou `pwsh`. O código do projeto é passado ao parser sem execução; arquivos com erro de sintaxe ou sem host disponível recebem diagnóstico.
- Os candidatos PowerShell expõem linha e nomes de parâmetros, mas não tipo de retorno nem entrypoint embutido; seguem executáveis manualmente por `command` e o protocolo JSON.
- Um teste sentinel verificou que um `Set-Content` no script analisado não foi executado. A descoberta encontrou a função e o parâmetro via AST.
- Verificação desta etapa: a suíte passou com 32 testes; `compileall` também passou. Esta análise não declara suporte semântico ou conexão automática para PowerShell.

## Etapa incremental — limites visíveis de resultados SQL

- O executor PostgreSQL → MySQL busca até 1.001 linhas para retornar no máximo 1.000 e informa `rows_truncated=true` quando há mais dados, evitando corte silencioso.
- Um driver simulado validou o limite e a indicação; nenhum servidor MySQL está disponível neste host para teste de integração.
- Verificação atual: `compileall` e 33 testes unitários passaram.

## Etapa incremental — descoberta em segundo plano

- A descoberta estática no desktop agora roda em uma thread de trabalho, deixando a janela interativa enquanto o parser do projeto está ocupado.
- Se a pasta selecionada mudar antes do fim da análise, o resultado antigo é descartado em vez de substituir o resumo do projeto atual.
- Testes de interface confirmaram a criação de rascunho após a descoberta assíncrona e o descarte de um resultado obsoleto quando a pasta muda.
- Verificação desta etapa: `compileall` passou e 34 testes unitários passaram.

## Etapa incremental — primeira adaptação SQL em memória

- O par PostgreSQL → MySQL agora remove `LIMIT ALL` quando não há `OFFSET` nem `FETCH`; a consulta sem limite preserva a semântica de resultado ilimitado.
- A adaptação usa tokens fora de strings e comentários, preserva o arquivo original e é exibida na análise/diálogo de confirmação. `LIMIT ALL OFFSET/FETCH` é bloqueado.
- Testes de unidade verificam a string alvo entregue ao driver simulado e que os bytes do arquivo fonte permanecem idênticos. Ainda falta validação em servidores PostgreSQL e MySQL reais.
- O exemplo `examples/sql-compat/limit-all.sql` foi analisado pela CLI: status `candidate`, estratégia `in-memory adaptation`, SQL alvo sem a cláusula e `source_modified=false`.
- Verificação desta etapa: `compileall` passou e 37 testes unitários passaram.

## Etapa incremental — preparação para GitHub

- Repositório Git local inicializado na branch `main`, ainda sem commit ou remoto.
- Adicionados workflow Windows CI, templates de issue e pull request, instruções de contribuição e segurança, changelog, `.gitattributes`, `.editorconfig` e exclusões de segredo/cache no `.gitignore`.
- Criado backlog explicativo com critérios de aceite para arquitetura, isolamento, adapters, SQL, desktop, distribuição, pesquisa e decisão de licença.
- Nenhum repositório remoto com o nome Clip K Engineer/ClipK foi encontrado na conta GitHub conectada; nenhuma issue foi publicada.
- A licença do projeto não foi escolhida e segue como decisão do proprietário antes de distribuição pública.
- As 5 configurações `.yml` do GitHub foram analisadas por PyYAML, `pyproject.toml` por `tomllib`, e os 16 Markdown passaram pela verificação de cabeçalho, imagem local e links relativos.
- Instalação editável em `.venv`, compilação Python, comando `clipk` instalado e suíte de 37 testes passaram. O workflow remoto não foi executado porque ainda não há repositório remoto.

## Implementação nesta revisão (2026-12-16)

- Adicionados `input-schema` e `output-schema` opcionais no manifesto `.clipk` v1, com caminhos contidos na raiz do projeto e validação do schema durante o parse/plano.
- Implementado subconjunto explícito de JSON Schema Draft 2020-12 no núcleo: `type`, `enum`, `const`, objetos, arrays, limites de tamanho e numéricos. Keywords desconhecidas são recusadas para não sugerir validação parcial.
- O runtime valida a entrada antes de iniciar cada componente e a saída JSON após receber o processo. A mensagem informa componente, porta e caminho do valor; `bool` não é tratado como `integer`, e extensões NaN/Infinity não padronizadas são rejeitadas.
- Adicionado exemplo executável `examples/json-contracts` e testes para sucesso, saída incompatível bloqueando a etapa seguinte, keywords não suportadas e fronteira booleano/inteiro.
- Timeout, saída acima do limite, falha do processo, JSON malformado e NaN foram exercitados por testes de regressão; o timeout ainda não garante encerrar processos descendentes e o limite de saída ainda é aplicado depois da captura.
- Verificação local desta revisão: `compileall` passou e 46 testes unitários passaram em Python 3.12.10. `plan` e execução CLI do exemplo JSON também passaram. Integração Rust, servidores PostgreSQL/MySQL, sandbox OS, distribuição Windows e decisão de licença continuam pendentes.

## Direção de produto esclarecida pelo proprietário (2026-12-16)

- Clip K deve funcionar como remendo compilado sobre projetos existentes: preservar fontes e sintaxes originais, aplicar tradução/adaptação na fronteira de execução e manter regras/configuração do remendo em arquivos `.clipk` versionados no mesmo Git.
- Implementados nesta v1 os adapters AST MySQL → PostgreSQL e PostgreSQL → MySQL com geração do SQL alvo, diff legível e bloqueio de erros reportados pelo parser/gerador.
- Adicionado o overlay `.clipk/patch.json` + `.clipk/history.jsonl` no Git; análise, início/falha/sucesso de execução salvam SQL de origem/destino, adapter, regra e status. Não grava credenciais nem resultados do banco.
- CLI e interface SQL usam os adapters; a execução exige aprovação e usa conexões configuradas por ambiente. Foi testado localmente compilando SQL, sem servidores reais.
- Cobertura de validação desta etapa: `compileall` e 52 testes unitários. SQL de até 10 MB por operação funciona como arquivo de remendo; migração de banco inteiro em streaming, rotinas/triggers, validação com servidores e TypeScript → Python continuam fora desta v1.
- A trilha agora registra também diagnósticos de compilação bloqueada, início/cancelamento de execução e razões de falha. Verificação final em 2026-12-16: `compileall` passou e os 52 testes passaram em Python 3.12.
