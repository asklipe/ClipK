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
- Contratos são nomes de tipos declarados; valores JSON não são verificados contra um schema.
- Scanner identifica por extensão, ignora diretórios de build comuns e não segue symlinks; não analisa conteúdo nem descobre projetos aninhados.
- Apenas grafos acíclicos com uma entrada por componente; sem fan-in, fan-out tipado, eventos ou estado.
- Nenhum suporte completo a linguagens foi declarado.
- Busca de originalidade foi documental e inicial, sem levantamento abrangente de patentes.
- O scanner SQL PostgreSQL → MySQL é lexical e parcial; `candidate` não garante compatibilidade semântica. A única adaptação confirmada é remover `LIMIT ALL` sem `OFFSET`/`FETCH`; os demais recursos específicos do PostgreSQL permanecem sem tradução. Nenhum servidor MySQL foi testado no ambiente e até um SELECT pode chamar funções com efeitos colaterais.
- A janela Tkinter foi construída e inicializada em teste, mas captura visual por automação do desktop não foi possível neste ambiente. A interface precisa de revisão visual em uma sessão Windows interativa.
- Ainda não há execução real PostgreSQL/MySQL de integração; a adaptação em memória precisa ser validada contra versões reais dos dois bancos.
- `entrypoint` embutido só suporta Python síncrono e JavaScript/CommonJS no Node.js. Outras linguagens e funções com múltiplos parâmetros exigem command/wrapper. Descoberta de funções é parcial; sugestões tipadas Python não comprovam contratos semânticos e não são aplicadas automaticamente.
- Geração de manifesto a partir de descoberta é limitada a funções Python síncronas e assinaturas de zero ou um argumento posicional. A validação do manifesto verifica nomes de contratos e arquivos, não serialização JSON, tipos concretos ou efeitos colaterais; o rascunho requer revisão.
- O executor genérico `command` deixa o formato aberto a runtimes externos, mas Atlas ainda não instala nem gerencia toolchains; `doctor` só verifica resolução básica de executáveis. Não há compatibilidade automática para linguagens arbitrárias, e a cobertura efetiva precisa ser medida por linguagem, runtime e versão.
- `clipk doctor` verifica somente a resolução de executáveis declarados. Não valida versão, SDK, dependências, importações, protocolo ou compatibilidade semântica.
- Descoberta PowerShell depende de `powershell.exe` ou `pwsh`, cobre apenas funções no escopo do script e seus nomes de parâmetros; não extrai tipo de retorno nem cria entrypoints.
- O módulo SQL retorna no máximo 1.000 linhas por instrução; agora marca `rows_truncated`, mas ainda não oferece paginação ou streaming.
