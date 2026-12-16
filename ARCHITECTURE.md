<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Arquitetura atual da plataforma</h3>

###

## Arquitetura desejada: camada de remendo compilado

Clip K opera sobre um repositório Git existente. O usuário mantém os arquivos com suas extensões e sintaxes originais; uma especificação `.clipk` lateral registra o adapter origem → destino, regras de compilação, versões e opções do remendo. Ao executar pelo Clip K, o compilador transforma a entrada em memória e a encaminha ao destino. Configuração funcional deve estar no repositório para que outro clone reproduza o mesmo remendo; segredos permanecem fora dele.

```text
fonte original + projeto Git + especificação .clipk
                    ↓
        parser da linguagem de origem
                    ↓
       AST/regras do adapter compatível
                    ↓
      código gerado para o destino
                    ↓
       validação e execução no alvo
```

Esse é o objetivo de produto, ainda não a implementação entregue. O primeiro par solicitado é MySQL → PostgreSQL. Para bancos inteiros, o compilador precisa ainda coordenar schema, tipos, constraints, índices, rotinas, dependências e dados. Um erro sem regra conhecida deve ser visível e interromper o fluxo, sem afirmar sucesso.

## Protótipo atual: runtime de coordenação

O primeiro núcleo usa Python 3.11+ e bibliotecas padrão para parser, CLI, interface desktop e coordenação. É uma escolha provisória: Python está instalado no ambiente de desenvolvimento e permite validar o contrato sem downloads. O runtime de produção ainda precisa de comparação com Rust quanto a isolamento, gestão de processos, distribuição e manutenção.

## Fluxo de dados

```text
projeto e fontes existentes
        ↓
inventário → descoberta estática → sugestões revisáveis
        ↓                                  ↓
manifesto .clipk ← rascunho validado ← revisão do usuário
        ↓
plano topológico → aprovação explícita → componentes em processos separados
        ↓
valores JSON, erros e resultados
```

O manifesto declara componentes, contratos nominais e conexões. O parser verifica arquivos dentro da pasta do projeto, executores exclusivos, igualdade textual dos rótulos, uma conexão de entrada por componente e ausência de ciclos. Schemas JSON opcionais validam valores antes/depois de executar cada etapa; sem schema, o contrato continua nominal. A validação estrutural não comprova equivalência semântica ou segurança.

## Responsabilidades dos módulos

- `clipk.project`: gramática `.clipk` v1, schemas de projeto contidos na raiz, validação e ordenação topológica.
- `clipk.contracts`: subconjunto explícito de JSON Schema Draft 2020-12 e validação dos valores de entrada/saída.
- `clipk.scanner`: inventário seguro por extensão; não executa ou interpreta arquivos.
- `clipk.discovery`: análise estática parcial de Python (AST), exports CommonJS (padrão lexical) e funções top-level PowerShell (parser AST do host instalado).
- `clipk.scaffold`: geração de manifesto de rascunho a partir de sugestões tipadas, com validação pelo parser e gravação exclusiva.
- `clipk.engine`: subprocessos com `shell=False`, ambiente mínimo, timeout, protocolo JSON e limites de saída pós-captura.
- `clipk.doctor`: pré-voo read-only de resolução de executáveis declarados.
- `clipk.compat`: catálogo, analisadores e executores de módulos de compatibilidade origem → destino.
- `clipk.cli` e `clipk.desktop`: superfícies de comando e Tkinter para os serviços compartilhados.

## Integração de linguagens

O protocolo JSON permite conectar runtimes sem reescrever os arquivos originais. Há adaptadores `entrypoint` embutidos para funções Python síncronas e funções exportadas CommonJS no Node.js. Qualquer outro executável pode ser chamado por `command` quando implementa o protocolo documentado; isso é extensão manual, não suporte automático do Clip K.

Um componente `command` recebe `{"input": null}` quando `input none`; um entrypoint embutido com `input none` é chamado sem argumentos. Componentes conectados recebem um único valor JSON. Logs não devem poluir `stdout`, que transporta o resultado JSON. Exemplos de integração real: Python → Node.js → Python e Python → PowerShell → Python. Rust está no manifesto de exemplo, mas não foi executado porque Cargo não está instalado neste host.

## Descoberta e rascunhos

A descoberta não importa nem executa código dos projetos. No desktop, ela roda em segundo plano para manter a janela responsiva, e resultados de uma pasta que deixou de estar selecionada são descartados. PowerShell usa `powershell.exe`/`pwsh` somente para chamar a API de parser da linguagem; se o host não estiver instalado, o resultado informa que a análise não ocorreu. Python produz sugestões quando a anotação de retorno coincide textualmente com a anotação do único parâmetro de outra função; JavaScript só identifica formas lexicais explícitas de export CommonJS. PowerShell não tem inferência de tipo ou adapter embutido. Essas evidências não demonstram semântica, layout JSON ou intenção.

O scaffold atual materializa somente uma parte das sugestões Python: funções síncronas com zero parâmetros na origem ou um argumento posicional anotado em nós conectados, no máximo uma ligação por entrada e grafo acíclico alcançável desde uma origem. O rascunho não modifica fontes e requer revisão humana antes de executar.

## Compatibilidade entre dialetos

O catálogo de módulos é compartilhado pela CLI e UI: MySQL → PostgreSQL e PostgreSQL → MySQL usam SQLGlot para analisar a origem em AST e gerar SQL alvo. SQL malformado ou constructos que o gerador declara não suportar bloqueiam a operação. O SQL fonte não é sobrescrito; o diff, código gerado e resultado são registrados em `.clipk/history.jsonl` no projeto Git. PyMySQL e psycopg são opcionais. `candidate` ainda não prova equivalência e ainda não há execução contra servidores reais validada.

Compatibilidade não é migração. Um módulo futuro poderá adaptar na memória sem salvar sobre a fonte apenas para regras versionadas e testadas. Diferenças de tipos, funções, concorrência e efeitos colaterais podem impedir equivalência; não se promete execução perfeita de qualquer programa em qualquer destino.

## Desktop e identidade

`clipk.desktop` usa Tkinter e oferece Workspace e SQL Compatibility. O Workspace inventaria arquivos, mostra plano, pré-voa executáveis, apresenta descoberta e gera manifestos de rascunho. SQL Compatibility seleciona um módulo do catálogo, analisa a fonte colada ou aberta, invalida análise após edição e exige confirmação antes de enviar ao destino. O cabeçalho usa o logotipo do usuário como recurso empacotado, com fallback textual.

## Linguagens e toolchains

O scanner reconhece mais de 30 extensões, incluindo PowerShell, e classifica desconhecidas sem assumir compatibilidade. `doctor` só resolve nomes em `PATH` ou executáveis relativos; não consulta versões, SDKs, bibliotecas, dependências ou comportamento. Ainda não há instalação automática de toolchains, parsing universal, gestão de plugins ou suporte semântico para a meta de 1.000 linguagens.

## Segurança e limites do runtime

`run` exige confirmação interativa ou `--approve-execution`, usa vetores de argumentos e `shell=False`, diretório do projeto, ambiente reduzido e timeout. O comando ainda executa com a conta do usuário e não possui sandbox, isolamento de rede/arquivos, limite de memória/CPU ou encerramento garantido de processos descendentes. O limite de saída é checado depois de capturar stdout/stderr e não evita consumo excessivo de memória.

## Próxima engenharia

1. Validar traduções e execução com versões reais de MySQL e PostgreSQL em ambiente de integração isolado.
2. Projetar inventário/schema e transferência de dados em streaming como fluxo separado da compilação de arquivos SQL.
3. Implementar isolamento OS e limites de recursos antes de executar projetos não confiáveis.
4. Completar visualização de conexões, logs e dependências, além de empacotamento e revisão visual da aplicação Windows.
5. Adicionar adapters de outros pares de linguagem somente com escopo, compiladores e testes próprios.
