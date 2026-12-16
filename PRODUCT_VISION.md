<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="../assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Objetivos, capacidades e limites do produto</h3>

###

Clip K Engineer será uma camada de compatibilidade e remendos versionados para projetos existentes. A pessoa escolhe uma origem e um destino, entrega o código original e executa pelo Clip K; um compilador/adaptador interpreta a sintaxe de origem, produz a forma aceita pelo destino e encaminha a execução sem exigir que os arquivos originais sejam reescritos ou renomeados. O projeto `.clipk` registra a especificação e as regras necessárias para que o remendo possa ser revisado e reproduzido por qualquer pessoa que clone o mesmo repositório Git.

O objetivo é dar uma experiência direta: selecionar o código ou a operação, escolher o destino, revisar a transformação aplicável e executar. Por exemplo, uma consulta escrita em MySQL pode ser enviada a PostgreSQL pelo Clip K com tradução na fronteira de execução; em uma combinação de linguagens, TypeScript pode ser compilado para uma forma executável em Python. Cada par de origem/destino precisa de um adapter real. A extensão `.clipk` descreve e versiona o remendo; ela não substitui as extensões dos arquivos fonte.

## Remendo sobre projeto Git existente

- Clip K pode ser usado sobre uma aplicação já existente. O código continua em seus arquivos `.ts`, `.py`, `.sql` e outros formatos originais; a pessoa não precisa converter o repositório inteiro para `.clipk`.
- Manifestos, mapeamentos, regras de compilação, versões de adapters e opções funcionais do remendo devem ficar em arquivos `.clipk` versionados junto ao projeto, para que o comportamento sobreviva a clones e revisões Git.
- O estado do remendo deve ser explícito e revisável: mostrar o que será traduzido, qual adapter/versionamento será usado e qual destino receberá a execução. O Clip K não deve esconder a transformação nem substituir a fonte original.
- Credenciais, tokens e segredos não entram nos arquivos versionados. Logs de execução podem ser salvos como artefatos separados quando configurados, com política para remover dados sensíveis.

## Capacidades distintas

### Compilação e execução entre linguagens

Código TypeScript, Python, Rust, C++ ou de outras linguagens pode ser encaminhado a uma implementação de destino por compiladores específicos. A conversão preserva o arquivo fonte e traduz apenas o conjunto de construções que o adapter consegue mapear. Isso não significa que todas as linguagens sejam universalmente intercambiáveis: diferenças de tipos, bibliotecas, concorrência, exceções e efeitos colaterais precisam ser cobertas por regras e testes.

### Compatibilidade na fronteira de execução

O usuário pode selecionar origem → destino, como MySQL → PostgreSQL, e apontar ou colar a sintaxe original. O Clip K compila/traduz a representação em memória e envia o resultado ao destino. O arquivo ou texto original permanece intacto. Construções para as quais não exista regra compatível devem produzir um diagnóstico acionável, não uma conversão silenciosamente incompleta.

“Sem editar o arquivo” não equivale a “sem adaptação interna”: runtimes têm gramáticas, tipos, bibliotecas e semânticas próprias. Quando for preciso adaptar, o módulo atua na fronteira de execução e mantém a fonte de origem intacta. Não deve dizer que uma conversão é perfeita sem validação e testes do comportamento relevante.

### Migração de banco de dados

Migrar um banco inteiro é um fluxo do remendo, além de traduzir consultas: inclui inventário de schema, tipos, tabelas, índices, constraints, sequences/identity, funções, triggers, views, permissões, dados, encoding e dependências. A ferramenta deve planejar e validar cada etapa no destino, informar objetos sem equivalência, permitir ensaio/diff e manter um caminho de recuperação. Executar uma consulta traduzida não é o mesmo que migrar todos os dados.

## Exemplo SQL

Na v1 MySQL → PostgreSQL, a interface e CLI aceitam SQL original e compilam instruções para PostgreSQL na fronteira de execução. O manifesto e histórico `.clipk` versionam adapter, transformações, fonte/destino e status. Uma migração de banco também precisa converter schema e dados, e não se resume a colar DDL; esse fluxo integral ainda não está implementado nem validado contra servidores reais.

Drivers e toolchains podem ser dependências do adapter. Credenciais ficam fora do manifesto e ações de escrita exigem configuração e confirmação explícitas, pois podem alterar dados.

## Cobertura sem promessa universal

“Qualquer linguagem” é uma meta extensível, não uma declaração de suporte pronto. Cada combinação deve ter matriz de parsing, transformação, semântica, execução, versões, dependências e testes. Compatibilidade limita-se aos recursos e versões efetivamente validados; quando uma construção não puder ser preservada, o Clip K deve parar e explicar o motivo.
