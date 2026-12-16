<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Especificação do manifesto .clipk v1</h3>

###

O manifesto é UTF-8, baseado em linhas e não é JSON/YAML/TOML renomeado. Aspas e tokens seguem `shlex` no parser Python; comentários começam com `#` em linha própria.

```text
clipk 1
project nome
component produtor
  language python
  input none
  output integer
  source components/producer.py
  command python components/producer.py
end
component consumidor
  language python
  input integer
  output report
  source components/consumer.py
  command python components/consumer.py
end
connect produtor.result -> consumidor.value
```

Cada componente declara exatamente um de `command` (executor externo e argumentos) ou `entrypoint` (função chamada por adaptador embutido). O valor JSON entra pelo protocolo comum. O tipo de saída declarado precisa corresponder literalmente ao tipo de entrada; a validação não inspeciona o valor para provar seu tipo. Só grafos acíclicos e uma conexão de entrada são válidos. A versão atual não migra manifestos; mudanças incompatíveis devem incrementar a versão.

Um componente pode acrescentar `input-schema caminho.json` e/ou `output-schema caminho.json`. Os arquivos ficam dentro da pasta do projeto e usam o subconjunto documentado de JSON Schema Draft 2020-12; o Clip K valida schemas ao ler o manifesto, entradas antes de iniciar cada componente e saídas após decodificar a resposta JSON. `input-schema` não é permitido em componentes com `input none`. Sem schema, a porta mantém apenas o rótulo nominal existente. A implementação não suporta `$ref`, combinadores, validação de formato, regex ou outros keywords não listados no protocolo.

`clipk scaffold` grava um rascunho usando as mesmas regras da versão 1, com o nome padrão `clipk.project.draft`. O parser aceita esse arquivo como caminho de manifesto, por exemplo `clipk plan pasta/clipk.project.draft`. A geração atual cobre somente conexões sugeridas por igualdade textual de anotações Python e não dá ao rascunho status de manifesto aprovado.

Detalhes do envelope, erros, isolamento e limites estão em [`COMPONENT_PROTOCOL.md`](COMPONENT_PROTOCOL.md).
