# Segurança

[Security Center](CENTER.md) integra leitura privada, análise estática dos três
helpers e planos de rotação na CLI/TUI, preservando os gestores e autenticação.

[KeePassXC e bootstrap privado](KEEPASSXC.md) distingue a criação inicial do
autostart, a autoridade local das preferências e os fatores/identidades privados.
A vista `inspect keepassxc-local-helpers` reúne três nomes observados preservados
manualmente, sem ler código/seleções ou acrescentar targets ao seletor `keepassxc`.

PAM, sudo/YubiKey e KeePassXC separam preferências revistas de inscrições privadas.
`./sysworkspace inspect authentication` aponta para o grupo opcional `yubikey`,
fragmentos HOME e procedimentos. SELinux continua enforcing quando assim observado;
o módulo local de energia é aplicado pelo gestor privilegiado, com backup do módulo.

Fonte: `files/` deste domínio para autenticação, `domains/hardware/selinux/` para o módulo de energia e manifestos
system/files para seleção. O gestor `system` é dono de ficheiros/ações privilegiados;
HOME é de `manage`. Dependências e passos manuais estão em [SYSTEM](../../docs/SYSTEM.md).
Consultar permissões e perfil com `audit`; este lê só metadados dos ficheiros de chave,
nunca os registos U2F, cofres ou tokens. Serviços expostos aparecem em listening_ports.

Alterar: preparar fontes, selecionar o grupo explícito, rever plano e validar num
ambiente apropriado antes da máquina real. Não testar autenticação bloqueando o login
ativo. Validadores Git em [SECURITY](../../docs/SECURITY.md); recuperação em [RECOVERY](../../docs/RECOVERY.md).
A auditoria não valida todas as regras SELinux, SSH, sudo ou a posse física da chave.

[Autenticação](AUTHENTICATION.md) distingue inputs versionados de outputs gerados
por authselect, inscrições privadas e dois históricos de recuperação. O cenário
VM authentication usa ferramentas reais para preview, instalação, seleção e
recuperação após reboot. Os pré-requisitos assinados incluem pam_u2f; pamtester
verifica password correta/incorreta e ausência de inscrição numa identidade
sintética antes/depois do reboot. Um subteste SSH nativo separado comprova uma
sessão de comando com password correta, UID esperado e recusa da password errada,
em loopback isolado, sem mudar PAM. Consola/login gráfico e sucesso com chave
física continuam fora dessa prova. Não altera autenticação na estação.

[SSH](SSH.md) identifica inputs OpenSSH/crypto-policies externos e a unidade
vendor, separando metadados RPM, observação selecionada e política efetiva.
O auditor recusa seleção vazia/ambígua; o fixture usa OpenSSH nativo isolado.

O autostart KeePassXC usa um seed em seeds/autostart, apenas quando o alvo está
ausente. O ficheiro privado existente e o seu modo são preservados; capture=false
impede importar seleções locais. A fonte não prova login, tray ou autenticação.
[Decisão e recuperação](../../docs/adr/0019-private-autostart-seed.md).

[Semgrep global e estado privado](../development/GLOBAL-TOOL-STATE.md) distingue
a ferramenta uv já declarada de settings/identidade/token locais. As regras e
resultados dos projetos conservam os seus próprios gestores.

[Preferências ABRT/sealert](../system/DIAGNOSTICS.md) conservam gestão local,
separadas de relatórios/AVCs e políticas SELinux. Não executar sugestões ou
alterar labels/módulos como parte da consulta do catálogo.

Os defaults de contexto SELinux pertencem à política Fedora. A [revisão P2](../../docs/reviews/2026-10-24-final-configuration-review.md)
regista a comparação por caminho, a normalização autorizada de 23 tipos e as
verificações posteriores. A operação usa restorecon selecionado, snapshot privado
e recuperação condicionada à identidade do alvo; não cria regras fcontext ou um
segundo gestor. [Limites dos backups históricos](../../docs/RECOVERY.md#metadados-após-manutenção-selinux).
