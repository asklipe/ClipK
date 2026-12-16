<div data-importer="image" align="center">
  <img data-importer="image" height="200" src="assets/clip-k-logo.png" alt="Logotipo ClipK" />
</div>

###

<h1 data-importer="text" align="left">ClipK</h1>

###

<h3 data-importer="text" align="left">Segurança e divulgação responsável</h3>

###

## Estado de suporte

O Clip K Engineer ainda é um protótipo 0.1, sem versões estáveis ou garantias de segurança. O processamento de projetos externos atualmente roda com as permissões do usuário e não é isolado por sandbox do sistema operacional. Não execute código de projetos não confiáveis.

## Reportar vulnerabilidades

Não publique credenciais, dados privados, exploits funcionais ou detalhes que exponham usuários em uma issue pública. Se a divulgação privada estiver habilitada no repositório GitHub, use **Security → Advisories → Report a vulnerability**. Caso contrário, contate o mantenedor por um canal privado antes de divulgar os detalhes.

Inclua somente evidências mínimas e sanitizadas: versão/commit, sistema operacional, pré-requisitos, passos de reprodução em ambiente autorizado, impacto observado e mitigação possível. Não teste serviços ou instalações de terceiros sem autorização explícita.

## Limites conhecidos

- A execução de componentes não possui isolamento de sistema operacional ou quotas completas de CPU, memória e processos descendentes.
- O adaptador PostgreSQL → MySQL é experimental, bloqueia algumas construções por análise lexical e não foi validado contra servidores reais.
- `SELECT` pode chamar funções com efeitos colaterais; a classificação lexical não prova que uma consulta seja inofensiva.

Veja [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md) para o estado técnico atualizado.
