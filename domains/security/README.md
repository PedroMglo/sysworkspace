# Segurança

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
