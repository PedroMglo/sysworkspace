# Validação

Automático (`check.py` + `unittest`, também no CI):

- JSON/TOML/Python válidos; nenhum `/home/pmglo` em `home/`, `profiles/`, `system/`.
- Todos os ficheiros dos manifestos existem; hashes dos assets em `manifests/assets.json`.
- Instalação completa num HOME temporário, idempotente, com rollback de conteúdo,
  permissões e links; recusa de symlinks em ancestrais e de backups corrompidos.
- Perfil portable sem o AOC, sem modo fixo do painel e sem números de série.
- `system.py`: fontes presentes, modos válidos, `@USER@` substituído, cópia de
  segurança antes de cada `install`, grupo `yubikey` nunca aplicado por defeito.
- `rede` (`tests/test_rede.py`, sistema simulado): comandos ausentes, sem
  permissão, com timeout ou com JSON inválido dão ❔ e nunca ✅; o netmap com
  falha root, sem `status.json` ou com mais de 15 min não é usado; regras
  5190/5200 com tabela, marca ou seletores errados, duplicadas ou com uma regra
  anterior que apanha a marca não passam; as constantes coincidem com o
  `proton-tailscale-routing`; fugas IPv4/IPv6/DNS e do controlo da Tailscale
  testadas por `ip route get`; o veredicto das portas segue a ordem do
  firewalld e só diz "bloqueado" com regra; o fingerprint deteta allowlists
  e mudanças de zona das interfaces da VPN, ignora contadores, handles e
  conjuntos dinâmicos e não trata VPN desligada nem fontes em falta como
  alteração; `netmap-dump` sem root regista a falha em vez de a gravar como dados.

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
