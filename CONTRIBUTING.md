<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Como contribuir</h3>

###

## Preparar o ambiente

O núcleo e a suíte de testes usam Python 3.11+; os exemplos executáveis também usam Node.js 22 e Windows PowerShell. No Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --editable .
```

Para executar o adaptador opcional MySQL, instale `py -m pip install --editable ".[mysql]"` e configure as variáveis `CLIPK_MYSQL_*` fora do repositório.

## Verificações locais

```powershell
python -m compileall -q clipk tests examples
python -m unittest discover -s tests -v
python -m clipk.cli compat analyze --from postgresql --to mysql examples/sql-compat/limit-all.sql
```

O teste MySQL usa driver simulado; ele não substitui integração com servidores PostgreSQL e MySQL reais. Não informe essa verificação como teste de servidor.

## Regras de contribuição

- Abra uma issue para mudanças de comportamento e associe o trabalho a critérios de aceitação verificáveis.
- Preserve os arquivos de origem analisados. Adaptações devem atuar sobre cópias em memória ou gerar arquivos novos com confirmação explícita.
- Registre limites por linguagem, runtime, dialeto e versão. Não transforme uma análise lexical ou um `candidate` em alegação de compatibilidade semântica.
- Para uma nova adaptação, inclua casos positivos, casos bloqueados, strings/comentários, erros e comprovação de que a fonte permaneceu intacta.
- Mantenha o núcleo executável sem serviço de IA e sem dependências pagas obrigatórias.
- Nunca inclua credenciais, tokens, dados de clientes ou arquivos de configuração locais.
- Atualize README/docs/PROGRESS.md e a matriz de compatibilidade quando o comportamento mudar.

## Pull requests

Use o modelo em `.github/PULL_REQUEST_TEMPLATE.md`. Informe comandos executados, resultados reais, versões usadas, limitações e qualquer teste de integração que ainda dependa de infraestrutura externa.
