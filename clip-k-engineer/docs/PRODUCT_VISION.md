<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Objetivos, capacidades e limites do produto</h3>

###

Clip K Engineer será uma bancada de engenharia para preservar componentes originais, conectá-los entre linguagens e executar código em runtimes compatíveis. Usuários escolhem módulos de acordo com a tarefa; a plataforma deve expor cobertura real, limitações, evidências e estado de validação.

## Capacidades distintas

### Integração poliglota

Componentes Rust, Python, C++, TypeScript ou outras linguagens podem participar de um fluxo comum por contratos explícitos e adaptadores. O objetivo é reutilizar cada código em sua linguagem original. Isso exige toolchains/runtime de cada componente e contratos de dados; não significa que todas as linguagens se tornam ABI ou runtime mutuamente compatíveis.

### Compatibilidade de dialeto e runtime

O usuário pode selecionar um módulo de origem → destino, como PostgreSQL → MySQL, e apontar ou colar seu código original. O arquivo original é preservado. Um módulo pode executar código inalterado quando a sintaxe e semântica forem verificadas, aplicar adaptação em memória/gateway sem sobrescrever a fonte, ou bloquear construções cuja semântica não possa ser preservada.

“Sem editar o arquivo” não equivale a “sem adaptação interna”: runtimes têm gramáticas, tipos, bibliotecas e semânticas próprias. Quando for preciso adaptar, o módulo atua na fronteira de execução e mantém a fonte de origem intacta. Não deve dizer que uma conversão é perfeita sem validação e testes do comportamento relevante.

### Migração assistida

Migração é uma tarefa separada de compatibilidade. Pode gerar código para outro destino, mas deve manter o original, mostrar diffs e validar resultados. Conversão não será misturada silenciosamente ao modo de execução sem alterações.

## Exemplo SQL

No modo PostgreSQL → MySQL, SELECTs candidatos do subconjunto compartilhado são encaminhados sem alteração, e a regra confirmada remove `LIMIT ALL` sem `OFFSET`/`FETCH` da cópia em memória enviada ao MySQL. Construções como `ILIKE`, `SERIAL`, `JSONB`, `RETURNING`, `ON CONFLICT`, arrays, casts `::` e operadores JSON PostgreSQL continuam bloqueadas até existir mapeamento apropriado e testes. A análise atual é lexical: status `candidate` não prova equivalência; servidor e testes de resultado continuam necessários.

O módulo não instala drivers ou bancos automaticamente. A execução requer driver opcional, conexão configurada fora do manifesto e aprovação explícita, pois pode alterar dados.

## Cobertura sem promessa universal

“Qualquer linguagem” é uma meta extensível, não uma declaração de suporte pronto. Cada combinação deve ter matriz de reconhecimento, parsing, semântica, adaptação, execução, versões, dependências e testes. Compatibilidade pode limitar-se a versões e subconjuntos bem definidos.
