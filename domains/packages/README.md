# Pacotes e ferramentas

`manifests/packages.json` define grupos DNF, origens e versões capturadas;
Este diretório contém repos/chaves; packages.json declara os seus caminhos. `flatpak.json` distingue instalações e
branches. `tooling.json` declara extensões, uv/npm; Python user é só observação.
Gestores: `packages.py` e `tooling.py`, orquestrados por `workstation.py`.

Consultar `list packages`, `inventory`, `discover` e os comandos `apps`, `plan` e
`packages.py verificar`. Para a origem de um executável RPM concreto usar
`rpm -qf /CAMINHO/DO/BINARIO`; se não tiver owner, cruzar o alvo com o catálogo e
rever a receita manual. Não atribuir origem só pelo nome do binário.

Alterar o grupo/fonte do manifesto, rever repos/assets e plano, aplicar só a
seleção pretendida. Dependências resolvidas por DNF não são automaticamente
requisitos pessoais. Hardware fica fora de `--todos`. Drift compara presença;
atualizações legítimas de versão são informação. Validação em `check.py`, testes
de pacotes e scanners; limites de disponibilidade/recuperação em
[RESTORE](../../docs/RESTORE.md) e [RECOVERY](../../docs/RECOVERY.md).
