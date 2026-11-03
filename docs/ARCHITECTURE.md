<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Arquitetura atual da plataforma</h3>

###

## Runtime de coordenação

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

O manifesto declara componentes, contratos nominais e conexões. O parser verifica arquivos dentro da pasta do projeto, executores exclusivos, igualdade textual dos rótulos, uma conexão de entrada por componente e ausência de ciclos. Isso não comprova que o dado runtime corresponda ao rótulo declarado.

## Responsabilidades dos módulos

- `clipk.project`: gramática `.clipk` v1, validação e ordenação topológica.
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

O catálogo de módulos é compartilhado pela CLI e UI. Hoje existe `postgresql-to-mysql`: o lexer bloqueia construções incompatíveis conhecidas e aceita somente SELECTs candidatos. O módulo remove `LIMIT ALL` sem `OFFSET`/`FETCH` na cópia em memória enviada ao MySQL, pois o limite ilimitado equivale a omitir a cláusula; strings, comentários e o arquivo original permanecem intactos. Outros recursos PostgreSQL permanecem bloqueados ou sem adaptação. PyMySQL é opcional, `candidate` não prova equivalência e ainda não há execução contra servidor MySQL validada.

Compatibilidade não é migração. Um módulo futuro poderá adaptar na memória sem salvar sobre a fonte apenas para regras versionadas e testadas. Diferenças de tipos, funções, concorrência e efeitos colaterais podem impedir equivalência; não se promete execução perfeita de qualquer programa em qualquer destino.

## Desktop e identidade

`clipk.desktop` usa Tkinter e oferece Workspace e SQL Compatibility. O Workspace inventaria arquivos, mostra plano, pré-voa executáveis, apresenta descoberta e gera manifestos de rascunho. SQL Compatibility seleciona um módulo do catálogo, analisa a fonte colada ou aberta, invalida análise após edição e exige confirmação antes de enviar ao destino. O cabeçalho usa o logotipo do usuário como recurso empacotado, com fallback textual.

## Linguagens e toolchains

O scanner reconhece mais de 30 extensões, incluindo PowerShell, e classifica desconhecidas sem assumir compatibilidade. `doctor` só resolve nomes em `PATH` ou executáveis relativos; não consulta versões, SDKs, bibliotecas, dependências ou comportamento. Ainda não há instalação automática de toolchains, parsing universal, gestão de plugins ou suporte semântico para a meta de 1.000 linguagens.

## Segurança e limites do runtime

`run` exige confirmação interativa ou `--approve-execution`, usa vetores de argumentos e `shell=False`, diretório do projeto, ambiente reduzido e timeout. O comando ainda executa com a conta do usuário e não possui sandbox, isolamento de rede/arquivos, limite de memória/CPU ou encerramento garantido de processos descendentes. O limite de saída é checado depois de capturar stdout/stderr e não evita consumo excessivo de memória.

## Próxima engenharia

1. Criar schemas verificáveis e contratos de dados com proveniência e testes de comportamento.
2. Adicionar módulos de dialeto com parser, mapeamentos em memória versionados e validação contra bancos reais e versões declaradas.
3. Formalizar adapters externos, gestão segura de toolchains e cobertura por runtime/versão.
4. Implementar isolamento OS e limites de recursos antes de executar projetos não confiáveis.
5. Completar visualização de conexões, logs e dependências, além de empacotamento e revisão visual da aplicação Windows.
