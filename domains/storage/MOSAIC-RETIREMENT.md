# Retirada definitiva do caminho legado MOSAIC

O proprietário confirmou em 01-12-2026 que o caminho legado deve desaparecer
por completo. A retirada remove a integração ativa; preserva os dados históricos.

O serviço `cloud-upload-mosaic.service` estava disabled/inactive, sem dependentes.
Foi arquivado fora do diretório de unidades em `~/.local/share/retired-workloads`.
Os helpers genéricos cloud-upload permanecem disponíveis: o exemplo foi trocado
por `/caminho/dados` e o battery-guard passou a exigir a unidade explicitamente.
Os ficheiros anteriores e hashes ficam no recibo privado
`~/.local/state/storage-governance/mosaic-user-retirement.json`.

A parte administrativa usa autenticação nativa:

```sh
pkexec --disable-internal-agent /usr/bin/python3 -I \
  /home/pmglo/sysworkspace/scripts/storage_retire_mosaic_admin.py \
  --uuid 0bd426a2-d2f3-4fa1-8e2d-f3db1001a227 --apply
```

O helper aceita apenas o bind exato `/mnt/sdisk-ssd-ext/MOSAIC-out` para
`~/MOSAIC-out`, montado no EXT4 com o UUID aprovado, e a linha fstab revista.
Faz um umount normal apenas desse alias; se estiver ocupado, recusa. Não usa
force/lazy e não desmonta o SSD principal. Renomeia o diretório interno oculto
para `~/.local/share/retired-workloads/mosaic-internal-*`, preservando os cerca
de 9,9 MiB anteriormente medidos. Renomeia o diretório externo para
`/mnt/sdisk-ssd-ext/.retired-mosaic-*`. Nenhum conteúdo é eliminado.
Remove exclusivamente a linha bind MOSAIC de fstab e recarrega o systemd.
As partições e restantes linhas, incluindo Windows/NTFS, permanecem iguais.

O journal root-only em `/var/lib/sysworkspace-storage-governance/mosaic-retirement-*`
regista cada fase, os nomes dos arquivos e `fstab.before`. Se houver interrupção,
inspecionar a fase antes de repetir: o helper recusa uma topologia diferente,
em vez de inventar um segundo arquivo ou forçar a operação.

Rollback administrativo: confirmar UUID e que os caminhos antigos continuam
ausentes; renomear os dois arquivos para os caminhos anteriores; restaurar
apenas a linha bind a partir de `fstab.before`, preservando quaisquer alterações
posteriores a fstab; recarregar systemd e montar apenas o alias. O ficheiro
original completo é prova de recuperação, não autorização para sobrescrever
alterações concorrentes. Rollback do serviço/helpers usa os arquivos e hashes
do recibo privado. A preferência atual é manter a retirada, sem reativar uploads.

O helper `/usr/local/sbin/sdisk-ssd-ext-attach` é gerado separadamente pela
[recipe optional-ssd](OPTIONAL-SSD.md) e não era alterado pela retirada:
continuava a montar `~/MOSAIC-out` e falhava em cada arranque. Depois de retirar
o MOSAIC, voltar a renderizar o helper sem esse alvo e confirmar
`systemctl show -p Result sdisk-ssd-ext-attach.service` = success (feito em 04-12-2026).

Validação final: os dois caminhos antigos não existem, `findmnt` não contém o
alias, a unidade user está not-found, fstab não contém MOSAIC e o SSD principal
mantém o UUID e mount point. Referências em inventários históricos observados
continuam evidência antiga; não são fontes de deploy nem recriam o serviço.
