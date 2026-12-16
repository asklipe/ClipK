<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Limites e problemas conhecidos</h3>

###

- Rust/Cargo não está instalado no ambiente de desenvolvimento usado nesta etapa; o exemplo Rust → Python está descrito e o plano valida, mas sua execução não foi confirmada.
- O runtime executa código arbitrário com os privilégios do usuário após aprovação. Não há sandbox, controle de rede/arquivos, isolamento de credenciais ou limite de memória/CPU. Timeout pode não encerrar subprocessos descendentes; limite de saída é verificado após captura e não é um limite de memória.
- Schemas JSON de entrada/saída validam valores em runtime no subconjunto documentado de Draft 2020-12. Combinadores, referências, formatos, padrões regex e vários outros keywords não são suportados; schemas não provam semântica, efeitos colaterais ou segurança.
- Scanner identifica por extensão, ignora diretórios de build comuns e não segue symlinks; não analisa conteúdo nem descobre projetos aninhados.
- Apenas grafos acíclicos com uma entrada por componente; sem fan-in, fan-out tipado, eventos ou estado.
- Nenhum suporte completo a linguagens foi declarado.
- Busca de originalidade foi documental e inicial, sem levantamento abrangente de patentes.
- A compilação SQL MySQL ↔ PostgreSQL usa parser/gerador SQLGlot e cobre apenas os constructos reconhecidos pela versão instalada. `candidate` não garante equivalência semântica, nem valida a versão ou estado do servidor destino. Nenhum servidor MySQL/PostgreSQL foi testado neste ambiente; DDL e DML podem alterar o alvo após aprovação.
- O remendo registra SQL completo de origem e destino em `.clipk/history.jsonl`; literais de negócio podem ser sensíveis. Credenciais não são registradas, mas desenvolvedores devem revisar o histórico antes de publicá-lo.
- A v1 compila até 10 MB de texto SQL por operação. Não transfere banco completo em streaming nem migra rotinas, triggers, dependências ou grandes volumes de linhas.
- A janela Tkinter foi construída e inicializada em teste, mas captura visual por automação do desktop não foi possível neste ambiente. A interface precisa de revisão visual em uma sessão Windows interativa.
- Ainda não há execução real PostgreSQL/MySQL de integração; a adaptação em memória precisa ser validada contra versões reais dos dois bancos.
- `entrypoint` embutido só suporta Python síncrono e JavaScript/CommonJS no Node.js. Outras linguagens e funções com múltiplos parâmetros exigem command/wrapper. Descoberta de funções é parcial; sugestões tipadas Python não comprovam contratos semânticos e não são aplicadas automaticamente.
- Geração de manifesto a partir de descoberta é limitada a funções Python síncronas e assinaturas de zero ou um argumento posicional. Rascunhos não criam schemas automaticamente; sem schema, o contrato segue nominal, e schemas declarados não provam efeitos colaterais ou segurança. O rascunho requer revisão.
- O executor genérico `command` deixa o formato aberto a runtimes externos, mas Atlas ainda não instala nem gerencia toolchains; `doctor` só verifica resolução básica de executáveis. Não há compatibilidade automática para linguagens arbitrárias, e a cobertura efetiva precisa ser medida por linguagem, runtime e versão.
- `clipk doctor` verifica somente a resolução de executáveis declarados. Não valida versão, SDK, dependências, importações, protocolo ou compatibilidade semântica.
- Descoberta PowerShell depende de `powershell.exe` ou `pwsh`, cobre apenas funções no escopo do script e seus nomes de parâmetros; não extrai tipo de retorno nem cria entrypoints.
- O módulo SQL retorna no máximo 1.000 linhas por instrução; agora marca `rows_truncated`, mas ainda não oferece paginação ou streaming.
