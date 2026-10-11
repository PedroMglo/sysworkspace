# Validação

Automático (`check.py` + `unittest`, também no CI):

- JSON/TOML/Python válidos; nenhum `/home/pmglo` em `home/`, `profiles/`, `system/`.
- Todos os ficheiros dos manifestos existem; hashes dos assets em `manifests/assets.json`.
- Instalação completa num HOME temporário, idempotente, com rollback de conteúdo,
  permissões e links; recusa de symlinks em ancestrais e de backups corrompidos.
- Perfil portable sem o AOC, sem modo fixo do painel e sem números de série.
- `system.py`: fontes presentes, modos válidos, `@USER@` substituído, cópia de
  segurança antes de cada `install`, grupo `yubikey` nunca aplicado por defeito.

Verificado no sistema real (11-10-2026): `manage.py capture` e `system.py plan`
sem diferenças face ao repositório; `packages.py --locked --optional` resolve
todas as versões; gitleaks sem fugas.

Não validado: reinstalação completa num Fedora limpo.

Após restaurar:

```sh
hyprctl configerrors
systemctl --user --failed; systemctl --failed
journalctl -b -p warning --no-pager | tail -50
rede
cat /sys/bus/pci/devices/0000:c4:00.0/power/runtime_status   # NVIDIA: suspended
```
