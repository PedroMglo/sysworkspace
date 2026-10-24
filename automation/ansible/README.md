# Ansible: observação e preparação sem deployment

`observe.yml` integra a validação do sysworkspace num playbook, sem ter uma
segunda declaração de ficheiros/pacotes. Não há roles de escrita nem ownership
sobre destinos nativos. Serve de ponto de integração testável antes de selecionar novos
recursos do anfitrião ainda sem gestor declarativo. Não é uma migração para Ansible.

Dependência opcional e isolada do projeto: `ansible-core==2.21.5` (PyPI).
Não instalar globalmente só para executar a CLI Python, que usa stdlib.

```sh
UV_CACHE_DIR=/tmp/sysworkspace-uv-cache uv venv /tmp/sysworkspace-ansible
UV_CACHE_DIR=/tmp/sysworkspace-uv-cache uv pip install --python /tmp/sysworkspace-ansible/bin/python --require-hashes -r automation/ansible/requirements.txt
ANSIBLE_LOCAL_TEMP=/tmp/sysworkspace-ansible-tmp /tmp/sysworkspace-ansible/bin/ansible-playbook -i localhost, automation/ansible/observe.yml --syntax-check
ANSIBLE_LOCAL_TEMP=/tmp/sysworkspace-ansible-tmp /tmp/sysworkspace-ansible/bin/ansible-playbook -i localhost, automation/ansible/observe.yml --check
```

Repetir sem `--check` continua a fazer só leituras e deve dar changed=0. Ansible
usa temporários locais e pode criar caches; não se promete zero escrita em disco.
Não recolhe facts gerais, ambientes ou conteúdo privado. A tarefa `command` tem
`check_mode: false` porque o comando específico `doctor --json` é de leitura;
essa exceção não deve ser copiada para comandos arbitrários. O resultado é no_log.
Os módulos Ansible e os playbooks podem ter efeitos mesmo num dry-run se o autor
assim os definir. A revisão do playbook é parte da segurança.

Antes de acrescentar uma role com escrita: escolher um recurso concreto sem dono,
definir um único owner no catálogo, testes de idempotência, plano, backup,
validação e recuperação; depois obter autorização de aplicação quando crítica.
Não permitir que a role e `system.py` escrevam concorrentemente o mesmo destino.
Sem daemon, UI, timer, conta de serviço ou portas adicionais nesta entrega.

render-optional-ssd.yml acrescenta uma utilização concreta de template/Jinja:
preparar três candidatos privados dentro de local/, sem become ou instalação.
UUID e escolhas da conta ficam num JSON privado; os templates têm uma única
localização em domains/storage/recipes/optional-ssd. A gestão nativa continua
manual e os writers system/HOME não recebem esses recursos.
[Contrato, parâmetros, validação e recuperação](../../domains/storage/OPTIONAL-SSD.md).

A suite testa a renderização real quando encontra o ambiente opcional em
.venv/ansible ou /tmp/sysworkspace-ansible. A validação CI Python 3.14 instala o
lock desse ambiente e executa o fixture; não depende de uma instalação global.
Renderizar candidatos não prova montagem, udev, dados, SELinux ou restauração do
anfitrião. Os módulos de templates são maduros, mas não substituem as transações
do gestor system para uma adoção futura.
