# Providers RPM e pacotes de hardware — 24-10-2026

Etapa P1 do [contrato integral](../DELIVERY.md), sem aplicação na workstation.
A [revisão anterior](2026-10-24-responsibilities.md) fica preservada com as suas
contagens e árvore testada; esta extensão não reescreve observações históricas.

## Decisões e consulta

- Quatro release RPMs conservam DNF/RPM e não viram requisitos de instalação;
  [bootstrap e recuperação](../../domains/packages/REPOSITORIES.md#decisão-administrativa-dos-quatro-providers--24-10-2026)
  continuam separados das transações RPM e das atualizações vendor.
- Cinco RPMs NVIDIA/CUDA conservam payload nativo e procedimento manual;
  [driver opt-in, módulos por kernel, SDK e toolkit](../../domains/hardware/PACKAGES.md)
  têm fronteiras explícitas, sem reinstalar nomes antigos da captura.
- `inspect observed-package:NOME --json` mostra o procedimento do domínio.
  As decisões estão nas duas regras já existentes de capture-policy.json;
  não há outra lista de pacotes desejados ou writer concorrente.

A consulta RPM dirigida confirmou cabeçalhos dos nove nomes. A política aceita
histórico não atribuído e mantém outros inputs, integridade, estado efetivo e
recuperação de transações explicitamente não certificados. O conjunto soma
**62 decisões administrativas em oito regras**. Restam 69 registos reportados:
quatro pacotes, 40 unidades, 24 executáveis e Coucou excluído; 68 para triagem.

## Evidência e limites

A árvore do índice **db7df85114b9a2947e67ee35854df6d77b0381d4** passou 1642 testes
nativos em 147,908 s, sem skips, e 1642 no Fedora isolado em 104,133 s, com os
30 skips explícitos do contentor. Passaram check.py, Ruff, Gitleaks índice/histórico,
Bandit, Actionlint, Zizmor e ShellCheck. O benchmark de três amostras passou:
restauro 2,3835 s e diff 0,0631 s. Os limites/CI não foram alterados. A verificação
limitada de 1097 paths Markdown inline não encontrou destinos em falta; não
valida anchors ou links externos.

Os testes preservam a autoridade de packages/system/create-or-verify dos
repositórios e a seleção opt-in do grupo NVIDIA. Perder a revisão reabre a fila,
sem mudar identidades/relações; não se criam instalação desejada, provider histórico
ou prova de bytes a partir da política. O preview JSON do grupo hardware-nvidia
devolveu execute=false; não é prova de disponibilidade ou de funcionamento GPU.

A leitura de metadados das 40 unidades pendentes consultou 39 por systemctl show.
A restante, sshd-unix-local@.service, foi confirmada pelo adaptador existente de
alias: /run/systemd/generator para o template vendor sshd@.service de OpenSSH.
Não se criou instância, leu conteúdo das unidades, executou generator, iniciou
serviço ou inspecionou autenticação. As máscaras de duas unidades user foram
observadas como tal. Isso prepara a próxima revisão, sem fechar esses âmbitos.

LinuxToys conserva o adiamento autorizado. Sudo não interativo não permitiu
consultar o estado offline; ausência de /system-update não prova fila vazia.
Não se removeu o pacote, cancelou a atualização ou reiniciou a máquina. P1/P2,
política PAM e entrega continuam pendentes. Commits/push permanecem suspensos e
HEAD é 9d9808c. Os registos privados desta etapa usam o prefixo provider-hardware;
pending-units-current-readonly.json e ssh-template-current-alias-metadata.json
guardam a leitura adicional. Alterações posteriores à árvore testada são
documentação, sem novos gestores/payloads privilegiados ou requisitos.
