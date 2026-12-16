<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Backlog inicial de issues</h3>

###

Este documento contém rascunhos prontos para serem abertos como issues depois que o repositório remoto existir. Eles **não são issues já criadas** e não têm números ou responsáveis atribuídos. Reordene prioridades após triagem e decisões do proprietário do produto.

## Próximas issues

### 1. Formalizar o modelo versionado de componentes e contratos

**Prioridade sugerida:** P1 · **Labels sugeridas:** `architecture`, `format`

Evoluir o manifesto `.clipk` além de nomes de tipos: entradas/saídas estruturadas, dependências, ciclo de vida, efeitos colaterais, recursos e capacidades de segurança, sem inferir compatibilidade por nomes semelhantes.

**Critérios de aceite:**

- Especificação versionada com gramática, invariantes e política de compatibilidade/migração.
- Contratos de dados verificáveis e representação de efeitos que possam ser desconhecidos, declarados ou testados.
- Exemplos válidos e inválidos executados pela CLI e cobertos por testes.
- Documentação distingue evidência estática, contrato declarado e comportamento medido.

### 2. Projetar e validar isolamento de execução no Windows

**Prioridade sugerida:** P0 antes de chamar execução externa de segura · **Labels sugeridas:** `security`, `runtime`

O protótipo executa componentes com as permissões do usuário. Definir uma fronteira de segurança real para processos, descendentes, tempo, memória, arquivos e rede; a aprovação na UI sozinha não é isolamento.

**Critérios de aceite:**

- Modelo de ameaças e capacidades permitidas documentados para Windows.
- Processos descendentes encerrados no cancelamento/timeout; limites verificáveis e erros explícitos.
- Testes negativos mostram que arquivos, rede e privilégios fora da política não são acessíveis no modo isolado.
- Um modo sem isolamento nunca é rotulado como sandbox e exige aviso/decisão explícita.

### 3. Definir API de adapters e kit de conformidade para linguagens

**Prioridade sugerida:** P1 · **Labels sugeridas:** `architecture`, `language-support`

Criar um contrato público para adapters de linguagem, versões de runtime, descoberta, invocação, serialização, cancelamento, diagnóstico e capacidades. O protocolo `command` é uma extensão manual, ainda não um ecossistema gerenciado.

**Critérios de aceite:**

- API de adapter e matriz de capacidades documentadas e versionadas.
- Adapter de referência fora do núcleo demonstra instalação, preflight, execução e erro tipado.
- Kit de conformidade exercita entradas, saídas, logs, timeout, cancelamento e caminhos de origem preservados.
- Cada linguagem indica explicitamente o que foi testado e o que permanece sem suporte.

### 4. Validar um fluxo Rust ↔ Python de primeira classe

**Prioridade sugerida:** P1 · **Labels sugeridas:** `language-support`, `integration`

O projeto tem um exemplo declarativo Rust → Python, mas ainda precisa validar a compilação Rust e a integração real como primeiro fluxo indicado pela especificação.

**Critérios de aceite:**

- CI instala a toolchain Rust estável definida pelo projeto e executa o pipeline real Rust → Python.
- Falhas de compilação, execução, timeout e JSON inválido produzem diagnósticos reproduzíveis.
- Fontes Rust/Python originais permanecem intactas; não há alegação de cobertura para versões não testadas.

### 5. Completar conformance suite real para MySQL ↔ PostgreSQL

**Prioridade sugerida:** P1 · **Labels sugeridas:** `compatibility`, `sql`, `testing`

O primeiro compilador bidirecional por AST está implementado com SQLGlot. Completar a matriz de versões e validar conversões/executores em servidores reais; ampliar para schema e transferência de dados streaming sem marcar constructos sem equivalência como aceitos.

**Critérios de aceite:**

- Matriz de versões origem/destino e regras aceitas, adaptadas ou bloqueadas.
- Cada regra possui casos de entrada, saída, erro, comentário/string, NULL/Unicode quando aplicável e semântica comparada.
- CI de integração executa fixtures nos bancos definidos; testes simulados continuam identificados como tais.
- O arquivo fonte permanece byte a byte idêntico; prévia/diff de SQL alvo aparece antes da execução.
- Escrita, DDL e consultas com efeitos colaterais continuam negadas até existir política própria.

### 6. Tornar os contratos JSON verificáveis em runtime

**Estado:** núcleo concluído para um subconjunto explícito de JSON Schema Draft 2020-12; a expansão para schemas completos permanece fora deste slice.

**Prioridade sugerida:** P1 · **Labels sugeridas:** `runtime`, `contracts`

Hoje as portas usam rótulos textuais e um rótulo igual não prova que valores JSON sejam compatíveis. Validar valores reais entre componentes e propagar erros de contrato de forma estruturada.

**Critérios de aceite:**

- Esquemas versionados podem ser declarados no manifesto e validados antes/depois de cada etapa.
- Testes incluem valores válidos, inválidos, grandes, Unicode e tipos numéricos/bool com fronteiras explícitas.
- Erros indicam componente, porta e caminho do valor sem despejar segredos nos logs.
- Conversões automáticas só ocorrem por regra declarada, testada e visível ao usuário.

### 7. Completar o fluxo de diagnóstico e controle no desktop

**Prioridade sugerida:** P2 · **Labels sugeridas:** `desktop`, `observability`

Transformar a janela atual em um fluxo de projeto revisável: relações do grafo, plano, status por componente, logs, progresso, cancelamento e artefatos de execução.

**Critérios de aceite:**

- Grafo visual corresponde ao plano validado pelo runtime.
- Logs e estados distinguem análise, aguardando aprovação, execução, sucesso, falha e cancelamento.
- Cancelar termina a execução segundo a política de isolamento sem deixar processos descendentes.
- Testes automatizados da UI cobrem fluxos e erros; revisão visual em Windows registrada.

### 8. Definir distribuição Windows repetível

**Prioridade sugerida:** P2 · **Labels sugeridas:** `release`, `windows`

Criar build instalável do desktop com versão, dependências, atualização e desinstalação documentadas, sem presumir que toolchains externos estejam incluídos.

**Critérios de aceite:**

- Artefato é gerado em CI a partir de uma tag e instalado em Windows limpo.
- CLI e UI inicializam; toolchains ausentes são detectados sem executar o projeto.
- Artefatos e hashes são publicados; assinatura fica identificada como pendente até haver certificado e processo aprovados.
- Guia separa runtime Clip K, adapters opcionais e toolchains do usuário.

### 9. Pesquisar estado da arte e delimitar contribuição própria

**Prioridade sugerida:** P1 · **Labels sugeridas:** `research`, `architecture`

Completar a comparação com RPC, FFI, gRPC, Apache Thrift, WebAssembly Component Model, GraalVM, sistemas de build e trabalhos acadêmicos. Não alegar originalidade absoluta sem revisão suficiente.

**Critérios de aceite:**

- Fontes primárias, data de consulta, problema resolvido e limitações registrados.
- Diferenciais Clip K são descritos como hipóteses técnicas e comparados com evidência.
- Riscos de sobreposição, patentes e tópicos que exigem aconselhamento especializado ficam explícitos.

### 10. Definir licença antes de distribuição pública

**Prioridade sugerida:** decisão do proprietário · **Labels sugeridas:** `project-governance`

O repositório ainda não inclui arquivo de licença. Escolher uma licença permissiva, recíproca ou proprietária é uma decisão de titularidade e distribuição; não está presumida neste backlog.

**Critérios de aceite:**

- Titular confirma a licença e a compatibilidade de dependências/ativos.
- Arquivo de licença correto é incluído e README passa a indicar o status.

## Triagem sugerida

1. Decidir licença e visibilidade do repositório antes de distribuição pública.
2. Priorizar modelo de contratos, isolamento e conformance SQL antes de ampliar alegações de compatibilidade.
3. Abrir uma issue por mudança com escopo e critérios próprios; não transformar este roadmap em promessa de entrega ou suporte.
