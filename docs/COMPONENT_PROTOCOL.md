<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Protocolo JSON entre componentes</h3>

###

Esta convenção permite que componentes em runtimes diferentes troquem um valor JSON sem que o Clip K reescreva seus arquivos. O adaptador pode ser uma lista de argumentos `command` no manifesto `.clipk` ou um `entrypoint` usando os adaptadores embutidos para Python e JavaScript/CommonJS.

## Requisição

O processo recebe uma única linha/serialização JSON por `stdin`:

```json
{"input": 42}
```

Para um componente inicial com `input none`, o valor é `null`. Para componentes conectados, é o resultado JSON do predecessor declarado no grafo.

## Resposta

- Código de saída `0`: `stdout` contém exatamente um valor JSON.
- Código diferente de `0`: falha; a mensagem de diagnóstico pode ser enviada em `stderr`.
- Logs de depuração não devem ser escritos em `stdout`.
- O processo recebe `cwd` igual à raiz do projeto e um ambiente reduzido.
- A execução tem timeout configurável no núcleo. O limite de saída atual é verificado depois da captura e ainda não limita o consumo de memória.

## Garantias e limites

- `shell=False`; argumentos são vetores separados.
- O Clip K conserva o processo/arquivo fonte e encaminha valores JSON.
- `entrypoint nome` carrega o arquivo declarado. Se `input` for `none`, chama a função sem argumentos; caso contrário, chama com um único valor JSON. Python usa `runpy`; JavaScript usa export CommonJS no Node.js. `print`/`console.log` vão para `stderr`. Componentes `command` continuam recebendo `{"input": null}` quando declarados como `input none`.
- Funções assíncronas Python e módulos JavaScript ESM ainda não são suportados pelo adaptador embutido.
- Portas declaradas no manifesto exigem igualdade literal de rótulos; não há schema runtime ou validação semântica do JSON.
- O protocolo é síncrono, um valor por componente, sem streaming, ciclo, chamada bidirecional, eventos ou compartilhamento de memória.
- A descoberta estática reconhece funções Python e padrões de export CommonJS. Tipos Python textualmente iguais podem gerar sugestão, mas não provam contrato comportamental; sugestões nunca criam ligações automaticamente. Para outras linguagens ou assinaturas incompatíveis, componentes precisam implementar a convenção ou ter adaptador/wrapper.

O exemplo Python → Node.js → Python comprova uma troca executada por três processos neste protocolo. Ele não implica suporte completo a Python ou JavaScript nem integração automática de arquivos preexistentes.
