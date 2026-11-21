# ADR 0038 — Security Center: metadados privados e planos

Estado: primeiro incremento implementado; operações de credenciais sem executor.

O pacote `workstation_core/security_center` separa leitores limitados, modelo,
planeamento e CLI. `experience/security_screens.py` apresenta a auditoria;
`security_registry_screens.py` contém os percursos de metadados. O adaptador
`security_center/metadata_operations.py` prepara diferenças, passa o scanner e
confirma o token do registo, sem depender de Textual. Não duplica gestores
HOME/system, cofre ou agentes.

As cinco autoridades são hardware, cofre pessoal, SSH/assinatura, serviços e
controlo sysworkspace. Configurações declaradas conservam manifestos/fontes.
Inventários ficam privados em local/security, fora do Git e sem promoção a
intenção. Nenhum segredo é campo válido do modelo. Publicação exige aprovação
por campo/valor e scanner, sem writer automático de inventários.

Serviços reutilizam ficheiros/controlos dos manifestos existentes. O getter
systemd aceita só metadados fixos e nunca Environment/SetCredential. Controlar
arranque não atribui ao sysworkspace a origem do fragmento de pacote. Certificados
exigem seleção explícita: ler byte a byte até ao primeiro END CERTIFICATE e
enviar só esse PEM ao OpenSSL evita prefetch de chaves em formatos combinados.
A comparação de fingerprint com metadados TLS é limitada ao ficheiro/snapshot;
não concede autorização ou comprova deployment, confiança ou acesso ao serviço.

O registo revisto usa `local/security-center/` do checkout principal, resolvido
pelo git-common-dir para evitar autoridades por worktree. Consultas/propostas
não criam estado; confirmações vinculam base e pedido exatos e usam o scanner,
lock de metadados e publicação atómica existente. Revisões são preservadas;
restauro repõe só metadados e nunca recua o histórico de provas. Não se reutiliza
um journal HOME para alegar recuperação de credenciais.

Planos conservam identidade/destinos originais e mostram metadados alterados.
As provas são referências/hashes declarados pelo utilizador, nunca conteúdo ou
verificação fictícia. Relações exigem IDs existentes e ausência de ciclos; isso
valida a estrutura, não a dependência real. Revogação/autorização nativa continuam
bloqueadas mesmo quando há declarações de sucesso/recuperação.

Leitores não avaliam SSH Match exec, abrem cofres ou carregam chaves no agente.
Os três helpers são analisados como AST com literais omitidos, nunca executados.
Ausência de ferramenta/permissão não certifica ausência de identidades. HOME
alternativo não consulta hardware/agentes reais. Não há autenticação inesperada.

O ciclo de vida distingue planeamento de execução. Revogar, distribuir e gerar
exigem adaptadores nativos e autorização. Rollback de ficheiros não recupera uma
credencial revogada ou clona uma chave FIDO2. Serviços não são forçados a exigir
presença humana e projetos conservam secrets/gestores próprios.

Não há nova dependência de runtime ou serviço residente. Cobertura, recuperação
e próximos incrementos estão no [guia](../../domains/security/CENTER.md).
