# Security Center — incremento funcional validado

A continuação foi desenvolvida na branch feature/security-center-20261025.
Em 26-10, depois da validação, o utilizador autorizou o ensaio físico selecionado,
commits assinados, publicação/PR e adoção do código no checkout canónico. Essa
autorização não inclui merge ou migração de credenciais. O resumo da interface
identifica o checkout/revisão efetivamente usados; publicar e adotar código não
aplica grupos HOME/system ou políticas de autenticação.

## Disponível

| Percurso | Implementação e limites |
| --- | --- |
| Auditoria privada | Capacidades YubiKey, públicos/referências SSH, Git signing, agentes/Secret Service, preferências KeePassXC, configuração selecionada GnuPG/PKCS#11 e authselect. Não abre cofres ou chaves privadas. |
| Helpers locais | Proveniência/metadados e AST dos três nomes selecionados, sem executar sequer --help. Origem histórica e fatores atuais não são inferidos. |
| Identidades | Registo privado único por repositório, partilhado pelas worktrees. Pesquisa e formulários de metadados; inventário não é importado como intenção. |
| Alteração controlada | Diferenças, scanner, confirmação do token/base e resultado verificado. Escrita concorrente invalida; operação sem diferenças não cria revisão. |
| Recuperação | Revisões privadas preservadas; recuperar metadados nunca recua provas ou restaura uma credencial revogada. |
| Rotação | Planos por tipo, razões e nove etapas. Provas humanas são identificadas como declarações; não ganham execução/autorização nativa. |
| Serviços | 16 unidades da seleção atual, derivadas dos manifestos. Ficheiro gerido e controlo de unidade são responsabilidades distintas. Não lê valores de credenciais. |
| Certificados | Seleção explícita do primeiro PEM público, sem prefetch de bloco seguinte; OpenSSL por stdin. Datas/fingerprint e comparação com identidade TLS privada, sem alegar deployment/confiança. |

Não há aplicação independente, novo cofre/agente, CA, serviço residente ou
dependência Python adicional. O OpenSSL já instalado foi declarado no grupo
opcional seguranca, com referência capturada; não foi feita instalação no anfitrião.
HOME/system, protocolos de locks/journals, PAM, assinatura Git e os writers nativos
conservam as suas responsabilidades. [ADR 0038](../adr/0038-security-center-private-metadata.md).

## Usar a versão desta continuação

Na worktree, executar o launcher local para garantir qual código se está a usar:

```sh
./sysworkspace ui
./sysworkspace security audit
./sysworkspace security keys
./sysworkspace security registry
./sysworkspace security certificates
```

Na TUI: Segurança → Identidades para registar/editar, planear, declarar provas
e recuperar; Segurança → Serviços e certificados para consultar fontes/runtime
ou escolher um candidato público. [Guia completo](../../domains/security/CENTER.md).

## Evidência de validação

- Suite completa: 2097 testes, 445,525 s, OK com quatro dispensas no ambiente
  isolado. Os quatro testes de locks DNF/RPM foram também executados com o Python
  do sistema em raízes temporárias e passaram; o código desses locks não mudou.
- Testes específicos de certificados/CLI/TUI: 11 OK. O comando do job de interface
  para os oito testes de segurança interativos passou com Python isolado e 80×24.
  A CI passa agora a executar também esses testes, mantendo os restantes gates.
- Ruff, Bandit, check.py e scanners/política existentes executados. A projeção
  inclui os ficheiros novos ainda não versionados; não inclui relatórios privados.
- Na conta real, consulta do certificado público do Cockpit e navegação pelas
  unidades declaradas passaram; cockpit.service permaneceu inativo antes/depois.
  Não foi feito handshake, renovação ou acesso à chave privada.
- Metadados/rotações/recuperação escritos só em ambientes temporários durante os
  ensaios. Cofres, agentes e fatores não foram alterados.

Os logs, fingerprints, relações locais, capturas e recibos ficam em local/ com
permissões privadas. Não são configuração desejada ou publicação autorizada.

## Operação específica e trabalho ainda aberto

Uma remoção de ficheiro SSH local foi realizada por escolha expressa e específica,
sem backup, após explicar a perda possível. O procedimento versionado está em
[SSH-FIDO2](../../domains/security/SSH-FIDO2.md); o recibo e o âmbito exato são
privados. A assinatura Git/configuração e os públicos foram preservados. Isso não
autoriza revogação remota ou limpeza geral e não comprova ausência global de cópias.

O ensaio físico selecionado foi executado após autorização própria em 26-10:
quatro desafios locais foram assinados pelo provider interno OpenSSH, sem agente
no processo do ensaio, e verificados com os quatro públicos selecionados.
Metadados/referências, públicos e configuração Git permaneceram intactos.
Isto não certifica residência, UV, ausência global de cópias ou recuperação.
O ensaio preparado limita o processo nativo e limpa o seu próprio grupo se
expirar ou for interrompido. Três testes sintéticos verificaram saída normal,
timeout com descendente e interrupção, preservando um processo independente.

As lacunas seguintes são explícitas: consumidores efetivos/validação de acesso,
demais origens não declaradas, provas específicas de OpenPGP/PIV/fornecedores e
recuperação privada real. Enrolment, distribuição, rotação/revogação e mudança de
fatores continuam sem execução automática. Não se declara a missão de nove fases
completa com base neste incremento; [limites e procedimentos](../../domains/security/CENTER.md).

## Revisão da PR #25

A revisão automática identificou dois contornos não cobertos pelos ensaios
iniciais: um symlink no diretório final de relatórios e a atualização do registo
num HOME alternativo. A disponibilização inicial foi revertida para o código
anterior enquanto se preparava a correção; não houve aplicação de configurações.

A escrita de relatórios passa a abrir local/security por descritores, com
O_DIRECTORY/O_NOFOLLOW e validação de dono/permissões; não segue uma substituição
do diretório por symlink. A verificação do contexto HOME passou para a entrada
comum de carregamento do registo, preservando os registos isolados explicitamente
injetados pelos testes. Abrir ou atualizar não permite contornar a fronteira.

Três novos testes cobrem symlinks nos dois níveis, substituição antes da abertura
e refresh pela TUI sem consulta ao registo real. O refresh de um registo sintético
continua funcional. Os 40 testes focados passaram, assim como Ruff e check.py;
hooks e CI da revisão corrigida continuam obrigatórios antes da nova adoção.
