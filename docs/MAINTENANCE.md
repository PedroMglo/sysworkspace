# Versionar alterações futuras

O repositório guarda uma cópia revista. As aplicações continuam a escrever nas
suas localizações normais, sem symlinks para o Git e sem commits automáticos.

```sh
cd ~/fedora-hyprland
python3 scripts/manage.py capture
python3 scripts/manage.py capture --write
git diff
python3 scripts/check.py
python3 -m unittest discover -s tests -v
gitleaks dir . --redact --no-banner
git add home profiles manifests scripts docs
git commit -m "Descrever a alteração do ambiente"
git push
```

`capture` lê apenas os destinos explicitamente autorizados no manifesto, converte
o HOME em `@HOME@` e filtra o estado DMS: não copia histórico do launcher, última
VPN, notificações ou notas. **Não é um detetor universal de segredos**; rever
sempre o diff, mesmo num repositório privado. Gitleaks é uma verificação adicional,
não uma prova de ausência de informação privada.

Se surgir um ficheiro novo necessário ao ambiente, adicioná-lo explicitamente a
`manifests/files.json`; não usar uma cópia recursiva de `~/.config`. Rever também
os overrides de `profiles/portable/home`, pois não são regenerados por `capture`.
As ligações systemd e fontes de terceiros não são atualizadas automaticamente.

Após atualizar pacotes, registar as novas versões em `manifests/packages.json`,
validar Lua, arrastos, grupos, monitores, DMS e portals. Não alterar hashes da
correção Aquamarine só para contornar a proteção de ABI.

Antes de restaurar uma versão anterior: `git switch --detach <commit>`, rever
`manage.py plan`, e só depois aplicar. Não há `git pull` automático durante login.
