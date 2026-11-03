<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Identidade e responsabilidades dos módulos</h3>

###

Esta é uma proposta de arquitetura para discussão conforme o código amadurecer. Nomes de módulos listados como "implementado" correspondem a responsabilidades existentes; os demais são propostas e não prometem recursos.

| Nome | Responsabilidade | Estado |
|---|---|---|
| Clip K Engineer | Produto e CLI | Protótipo CLI |
| Clip K Prism | Inventário e identificação conservadora de linguagens | Inventário por extensão implementado; não analisa sintaxe |
| Clip K Weave | Grafo explícito de componentes, contratos e conexões | Parcialmente implementado; evidência/proveniência ainda ausente |
| Clip K Pulse | Planejamento e coordenação da execução | Execução linear por subprocessos implementada |
| Clip K Shield | Política de autorização e defesa do runtime | Confirmação, caminho de fonte contido, sem shell, timeout; sem sandbox |
| Clip K Forge | Geração de adaptadores e artefatos | Proposta, não implementado |
| Clip K Atlas | Catálogo/versionamento de toolchains e níveis de suporte | Proposta, não implementado |
| Clip K Trace | Logs estruturados e rastreio causal de execução | Proposta; CLI imprime resultados/erros simples |

O formato é chamado **manifesto Clip K versão 1** e usa a extensão `.clipk`. O protocolo provisório chama-se **contrato de subprocesso JSON v1**: um envelope JSON em stdin e um único resultado JSON em stdout. Este nome descreve somente a convenção atual, não um protocolo de rede ou ABI novo.

Os nomes serão revistos quando os contratos técnicos amadurecerem. A nomenclatura não deve sugerir grau de compatibilidade ou segurança superior ao que os testes confirmam.

## Módulo de compatibilidade

Proposta atual: `Clip K Compat` como nome da família de módulos origem → destino (ex.: PostgreSQL → MySQL). É uma proposta, não funcionalidade universal; o módulo inicial faz análise lexical, adapta `LIMIT ALL` sem offset em memória e encaminha outros SELECTs candidatos sem alteração.
