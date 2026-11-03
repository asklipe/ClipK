<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Comparação inicial de tecnologias</h3>

###

Data da pesquisa: 2026-11-02. Esta é uma comparação inicial de documentação pública, não uma busca exaustiva de patentes nem uma conclusão jurídica de novidade.

| Tecnologia | Resolve | Limite para a proposta Clip K | Fonte primária |
|---|---|---|---|
| WebAssembly Component Model / WIT | Contratos tipados, imports/exports e composição de componentes Wasm | Exige componentes compatíveis com o modelo/ABI; não descobre automaticamente a semântica de fontes nativas arbitrárias | [WIT](https://github.com/WebAssembly/component-model/blob/main/design/mvp/WIT.md), [Componentes](https://component-model.bytecodealliance.org/design/components.html) |
| gRPC / Protocol Buffers | Chamadas RPC e contratos de serviço com suporte em diversas linguagens | Define transporte e chamadas; não analisa responsabilidades de repositórios ou autoriza inferências de conexão | [Introdução gRPC](https://grpc.io/docs/what-is-grpc/introduction/), [linguagens](https://grpc.io/docs/languages/) |
| GraalVM Polyglot | Interoperabilidade de linguagens suportadas numa VM comum via protocolo polyglot | Requer runtime/linguagens compatíveis; não é um coordenador universal de toolchains para qualquer diretório heterogêneo | [Polyglot programming](https://www.graalvm.org/latest/reference-manual/polyglot-programming/), [LLVM interop](https://www.graalvm.org/latest/reference-manual/llvm/Interoperability/) |
| Apache Thrift | IDL, geração de bindings, serviços e transporte para linguagens suportadas | Exige contratos IDL e bindings; não descobre responsabilidades de fontes arbitrárias. A matriz registra níveis diferentes de suporte e testes por linguagem | [IDL](https://thrift.apache.org/docs/idl), [matriz de linguagens](https://thrift.apache.org/docs/Languages.html) |
| FFI (exemplo: Rust/C ABI) | Chamadas entre bibliotecas nativas usando ABI e declarações explícitas | Integração de baixo nível; exige declarar assinaturas corretamente e pode ser insegura, conforme a documentação de Rust | [Rust `extern`](https://doc.rust-lang.org/stable/core/keyword.extern.html), [Rustonomicon FFI](https://doc.rust-lang.org/nomicon/ffi.html) |
| Tree-sitter | Parsing incremental e árvores sintáticas por gramática | Sintaxe não fornece sozinha contratos, efeitos, capacidades ou evidência suficiente para ligar comportamentos | [Parser API](https://tree-sitter.github.io/node-tree-sitter/classes/Parser.html) |
| Pesquisa em análise poliglota (AXA, CodeQL multilíngue) | Reutilização e integração de análises monolíngues para rastrear relações e fluxos em fronteiras de linguagem | Trabalhos publicados confirmam que análise de relações entre linguagens é uma linha existente; logo, o Clip K deve reivindicar apenas contribuições específicas e medidas | [AXA, ASE 2024](https://conf.researchr.org/details/ase-2024/ase-2024-research/96/AXA-Cross-Language-Analysis-through-Integration-of-Single-Language-Analyses), [análise multilíngue com CodeQL](https://onlinelibrary.wiley.com/doi/10.1002/spe.3199) |
| Orquestração de tarefas | Ordenação e execução de trabalhos/processos, em geral a partir de configuração | Coordenação é uma categoria estabelecida; por si só não resolve como inferir contratos semânticos entre componentes | Comparação conceitual; levantamento de produtos específico ainda não realizado |

### Patentes e abrangência

Não foi feita busca sistemática em patentes. Uma consulta preliminar ao índice público não substitui análise por reivindicações, famílias de patentes, jurisdições e estado jurídico. Portanto, a originalidade jurídica permanece não avaliada.

## Contribuição pretendida, ainda hipótese

O Clip K não reivindica ter inventado RPC, análise estática, grafos ou interoperabilidade poliglota. A contribuição a investigar é um **grafo de integração com evidências rastreáveis**: cada componente e aresta carrega contrato, origem da evidência (manifesto, análise estática, teste observado ou decisão humana), validade e risco; o plano só pode promover uma aresta sugerida a executável após verificações e aprovação compatíveis com a política do projeto. O protótipo atual implementa somente grafo explícito e validação estrutural, não o mecanismo completo de evidências.

## Hipóteses e riscos

1. Evidências combinadas (contrato + fluxo de dados + teste) podem reduzir ligações falsas em relação a nomes semelhantes — requer corpus e medição.
2. Um formato declarativo próprio pode expressar política e proveniência de modo mais útil que IDLs isoladas — requer comparação de ergonomia.
3. A cobertura de 1.000 linguagens depende de adaptadores e níveis de suporte; reconhecimento não implica compreensão ou execução.
4. Análise automática de comportamento entre linguagens pode ser indecidível ou incompleta em casos gerais; o produto precisa mostrar incerteza e pedir confirmação.
5. Não foi feita busca de patentes abrangente. Nenhuma afirmação de originalidade absoluta é feita.

## Interpretação

As limitações descritas na coluna Clip K são inferências de escopo a partir dos objetivos e contratos documentados de cada tecnologia, não citações de avaliações dos próprios projetos. O trabalho AXA e a pesquisa de análise multilíngue mostram que integrar análises por linguagem já é pesquisado; a hipótese do Clip K precisará ser comparada experimentalmente contra essas abordagens, não apenas contra RPC/IDLs.
