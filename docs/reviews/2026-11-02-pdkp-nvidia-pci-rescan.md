# HOST-GPU-007 — enumeração PCI limitada

O proprietário pediu «a gpu deveria estar ativa, deteta e resolve» em resposta
ao pedido explícito de um único rescan PCI. Procedimento: contar dispositivos
NVIDIA, escrever uma única vez 1 em /sys/bus/pci/rescan se ausentes, voltar a
verificar PCI e nvidia-smi. Sem instalação/carregamento de drivers, MUX, firmware,
reinício, rede ou interrupção de sessão. Não repetir por tentativa.

O rescan não altera configuração persistente nem remove dispositivos. Se não
recuperar a GPU, conservar o diagnóstico e rever a causa; não ampliar o âmbito
a alterações de firmware/drivers sem plano. Evidência privada pertence ao
projeto Knowledge, não é copiada para este repositório. Nenhum documento é lido.

Commits suspensos por instrução posterior do proprietário; hooks e assinatura
permanecem ativos. Este procedimento fica nos fontes, sem commit nesta fase.

Estado: preparado, execução/resultados a registar abaixo.

Resultado: {"pci_before": 0, "pci_after": 0, "rescan_attempted": true, "rescan_write_succeeded": false, "sudo_authentication_required": true, "nvidia_smi_succeeded": false, "persistent_configuration_changed": false, "commits_suspended": true}

Tentativa com autenticação nativa: {"native_auth_attempted": true, "rescan_write_succeeded": false, "pci_after": 0, "nvidia_smi_succeeded": false}

PAM polkit-1 inclui system-auth com pam_u2f required; YubiKey USB presente. Segunda autenticação nativa após explicar esse requisito: {"rescan_write_succeeded": false, "pci_after": 0, "nvidia_smi_succeeded": false}


## Fecho autorizado em2026-11-04

O proprietário confirmou a NVIDIA novamente operacional; nvidia-smi de leitura
confirmou RTX4060Laptop/driver615.78.08. O agente não executou um rescan com
sucesso, não instalou/carregou drivers nem mudou firmware, PAM ou energia.
As tentativas anteriores falharam antes da escrita; não atribuir-lhes a recuperação.
Sudo normal usa sudo-yubikey; o diagnóstico polkit/system-auth acima só descreve
a tentativa gráfica e não caracteriza todo o sudo. Nenhuma autenticação foi alterada.
O proprietário autorizou agora a conclusão até produção e os commits focados
de integração sysworkspace necessários, conservando hooks/assinatura ativos.
