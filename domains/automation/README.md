# Automação e contexto dos agentes

Este domínio contém a integração da CLI e instruções/preferências revistas dos
agentes globais (Codex/Claude e a skill/perfil da estação). O manifesto HOME seleciona ficheiros,
não exporta diretórios de sessões, providers, MCP, tokens ou memória privada.
Os projetos continuam a gerir os seus ambientes e workloads.

Consultar `paths --domain automation`, `inspect codex-context` e `coverage`.
As regras de estação têm uma fonte no Git e deployment normal para os destinos
selecionados. Alterar essas origens, rever plan HOME e aplicar só o âmbito revisto;
novas sessões carregam instruções, sessões abertas podem precisar de as reler.

O piloto [Ansible](../../automation/ansible/README.md) é automação do repositório,
sem outro estado desejado: consulta doctor, não gere destinos em concorrência.
Timers observados não são adotados. Validação nos testes/gates e recuperação pelo
backup HOME; credenciais e hooks privados continuam sob gestão local separada.

A CLI global é um launcher regular em `~/.local/bin/sysworkspace`; o apontador
`~/.config/sysworkspace/repository` é renderizado a partir do checkout que a
instala, com modo 0600 e captura desativada. Não há cópia do motor Python fora do
Git nem fallback silencioso para outro checkout. A variável explícita
`SYSWORKSPACE_REPO` permite uma seleção temporária. Fonte, destinos e procedimento:
`inspect sysworkspace` e [registo da CLI](../../docs/OPERATIONS.md#registar-a-cli-na-conta).
