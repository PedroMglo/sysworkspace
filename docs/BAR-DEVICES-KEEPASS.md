# Discos, periféricos e cofre na barra

O widget `udiskieMenu` mantém o identificador existente, mas apresenta um painel
próprio, em português, através de `dispositivos-barra`. A fonte é `lsblk --tree
--json`: inclui discos USB mesmo com `RM=0`, partições desmontadas ou sem sistema
de ficheiros reconhecido, rótulos, capacidades e todos os pontos de montagem.
Leitores sem cartão aparecem à parte. O separador USB lê nomes, portas e IDs
de produto em sysfs; não lê números de série, não duplica armazenamento nem hubs.
A lista atualiza ao abrir, de cinco em cinco segundos enquanto está aberta e
através de Atualizar. Dispositivos Bluetooth continuam no painel Bluetooth.

Abrir usa Dolphin; montar/desmontar usa UDisks e desbloquear LUKS usa o diálogo
do udiskie. Remover em segurança desmonta primeiro os volumes e só depois pede
o corte de alimentação ao UDisks. Uma falha de desmontagem interrompe a remoção;
não há desmontagem forçada. As ações voltam a consultar o hardware antes de
aceitar o caminho, excluindo discos internos e dispositivos já desligados.
O udiskie continua responsável pela montagem automática.

O widget `keepassTray` substitui apenas o ícone KeePassXC nesta barra. Um clique
abre um menu com estado e ações explícitas para desbloquear, bloquear ou abrir
a aplicação. O ícone nativo mantém-se registado, mas é filtrado na sessão DMS
por `DMS_HIDE_TRAYIDS=udiskie,KeePassXC`.

`keepassxc-barra` usa o socket local da integração de browser já ativada, com
chaves NaCl efémeras e sem associação persistente. Consulta exclusivamente
`get-databasehash` e descarta o hash. Apenas a ação Desbloquear envia
`triggerUnlock=true`, que pede o diálogo nativo KeePassXC; a palavra-passe e
a YubiKey são tratadas pela própria aplicação. O helper nunca recebe
credenciais, não lista entradas e não lê o ficheiro do cofre. Um lock de runtime
serializa consultas de várias barras e um ID estável evita acumular clientes.

Requisitos: KeePassXC 2.7.12 com integração de browser e desbloqueio por browser
ativados (Browser → UnlockDatabase), `python3-pynacl`, UDisks, udiskie e Dolphin.
Não há troca de fatores de autenticação, alterações ao cofre nem atualização
para uma versão beta. Para outro sistema, restaurar os ficheiros declarados,
recarregar as unidades do utilizador e reiniciar `dms.service`.

Referências do protocolo: [BrowserAction.cpp](https://github.com/keepassxreboot/keepassxc/blob/2.7.12/src/browser/BrowserAction.cpp),
[BrowserService.cpp](https://github.com/keepassxreboot/keepassxc/blob/2.7.12/src/browser/BrowserService.cpp)
e [DatabaseTabWidget.cpp](https://github.com/keepassxreboot/keepassxc/blob/2.7.12/src/gui/DatabaseTabWidget.cpp).

Verificação: testes de inventário com SSD fixo USB, partições desconhecidas,
leitores vazios, remoção interrompida por volume ocupado e rejeição de disco
interno/desligado. Testes do protocolo verificam encriptação, nonce de resposta,
consulta sem desbloqueio e pedido explícito sem associação/acesso a entradas.
Os painéis foram carregados e inspecionados na sessão DMS. Um ensaio com um
cofre temporário, configuração própria, runtime e bus D-Bus separados confirmou
que a consulta não mostra a janela principal e que Desbloquear abre só um
diálogo nativo. O cofre pessoal não foi bloqueado nem alterado para este ensaio.
