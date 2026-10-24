# Uso quotidiano do sysworkspace — experiência desejada

> Especificação de produto e guia operacional, pedido em 24-10-2026. **A CLI existente é a referência para o que funciona hoje; os comandos identificados como propostas ainda não existem.** Esta página orienta implementações futuras, sem interromper a missão principal de [DELIVERY](DELIVERY.md). A fila e a ordem P0–P3 estão em [POST-DELIVERY-OPTIMIZATION](POST-DELIVERY-OPTIMIZATION.md).

## Objetivo de experiência

O utilizador deve **continuar a usar o Fedora normalmente**, sem necessidade de pensar em Git ou manifestos para tarefas pessoais. O sysworkspace é uma camada de conhecimento e controlo **a pedido**, não um impedimento à utilização do PC.

Cinco princípios de aceitação:

1. **Liberdade por omissão:** criar/mover/remover pastas pessoais, documentos, fotografias e projetos, utilizar aplicações, testar preferências ou mudar temporariamente de rede/VPN não exige Git, checkpoint ou comando sysworkspace. Nenhuma descoberta desencadeia escrita, limpeza ou sincronização automática.
2. **Um ponto de entrada simples:** localizar, entender, alterar, validar e recuperar componentes geridos sem memorizar os caminhos internos do Linux. Usar a CLI já existente, acrescentando atalhos apenas onde houver benefício concreto.
3. **Propriedade explícita:** cada recurso tem um único writer/gestor; o Git é a fonte desejada **apenas** dos recursos declarados. O estado dinâmico/privado da aplicação, dados, repositórios de projetos e workloads ficam com o respetivo proprietário.
4. **Experiência segura:** consulta e pré-visualização primeiro; escrita sempre seletiva, com validação, backup/recovery no âmbito suportado e consentimento para ações críticas. Um relatório incompleto deve aparecer como **unknown**, nunca como “tudo bem”.
5. **Esforço mínimo:** para tarefas comuns, poucos comandos, mensagens em português legíveis, seleção por componente e explicações contextuais. Não introduzir daemons, commits automáticos, dashboards pesados ou notificações permanentes por omissão.

## Três formas de usar a máquina

| Situação | Experiência | Git e reversão |
| --- | --- | --- |
| **Livre: utilização diária** | Dolphin, terminal, definições das apps, instalações experimentais e pastas pessoais continuam normais. | Alterações pessoais não entram no Git. Alterações manuais numa configuração gerida podem produzir drift, mas nunca são revertidas automaticamente. |
| **Gerida: configuração persistente importante** | Encontrar componente, escolher fonte/gestor, rever alterações, plan, apply seletivo, verificar resultado. | Versionar a decisão persistente com commit revisto; a recuperação segue o gestor específico. |
| **Assistida: pedido ao Codex** | O agente consulta o catálogo e o Fedora observado, identifica owner/impacto, altera a fonte de verdade e valida antes de aplicar mudanças autorizadas. | O agente deve cumprir [AGENTS.md](../AGENTS.md): atualizar sysworkspace para mudanças persistentes do anfitrião, preservar worktrees, regras de assinatura, hooks, CI e fronteiras de projetos. |

A regra permanente de versionamento dirigida aos **agentes** não proíbe o utilizador de fazer experiências manuais nem impõe commits a pastas pessoais.

## Percursos com comandos existentes

Os exemplos com `./sysworkspace` são executados na raiz do checkout. A instalação opcional da CLI no PATH está descrita em [OPERATIONS](OPERATIONS.md#registar-a-cli-na-conta).

### A. Quero compreender algo, sem alterar nada

```sh
./sysworkspace list components
./sysworkspace inspect tailscale
./sysworkspace paths --domain networking
./sysworkspace dependencies routing --reverse
./sysworkspace doctor
```

`inspect` e `paths` distinguem fonte Git, destino Linux, owner, relações e âmbito observado. `dependencies` informa relações conhecidas, não um mapa completo de impactos. Usar `--live` apenas quando for necessária uma observação adicional suportada.

### B. Alterei manualmente uma preferência e quero decidir

```sh
./sysworkspace drift
./sysworkspace inspect hyprland
```

Se a preferência pertence a uma app com output gerado, a fonte deve ser um input/fragmento/semente autorizado, não a cópia indiscriminada do output. Se a alteração for desejável, utilizar a captura **seletiva, suportada e revista** pelo gestor; verificar o diff e os segredos antes do commit. Se for indesejada, preparar a reaplicação do alvo gerido. Drift não deteta todas as alterações, nem considera preferências pessoais fora dos manifestos como erro.

### C. Quero voltar à **fonte versionada** de um ficheiro gerido

```sh
./sysworkspace plan --layer home --home-target .config/hypr/conf/binds.lua
# Depois de rever o plano e confirmar que aceito substituir a alteração local:
./sysworkspace apply --layer home --home-target .config/hypr/conf/binds.lua
```

Reaplicar a fonte Git **não é** fazer rollback de uma transação. Os gestores distinguem `history`, `rollback` e `recover`, com limites em [RECOVERY](RECOVERY.md). Guardar o caminho do backup apresentado; não usar `--force` por rotina. É **incorreto** prometer “voltar toda a máquina ao estado original”: pacotes, boot, dados, credenciais e workloads podem exigir procedimentos próprios.

### D. Instalei uma aplicação manualmente

```sh
./sysworkspace discover
./sysworkspace coverage --pending --json
```

A instalação continua a funcionar fora do catálogo. A descoberta não adota automaticamente a aplicação, não remove pacotes nem instala dependências. Se se decidir torná-la requisito global, usar os manifestos e o gestor responsável. Código e dependências locais de projetos ficam fora.

### E. Preciso de modificar configurações críticas

```sh
./sysworkspace inspect routing
./sysworkspace dependencies routing --live
./sysworkspace plan --layer system --system-group network
```

Este exemplo **só consulta/prepara**. Regras Proton VPN + Tailscale, firewalld, routing, DNS, PAM, sudo/YubiKey, boot e drivers requerem validação e recuperação adequadas antes de qualquer apply autorizado. Não usar `apply` de grupos inteiros apenas para experimentar. O ambiente Fedora isolado é preferível para cenários de falha.

## UX a implementar **após** a missão principal

Estes são comandos/experiências **propostos**, e não capacidades instaladas. Avaliar por complexidade e benefício; reutilizar catálogo, gestores, snapshots, diffs, planos e journals existentes.

| Intenção do utilizador | Comportamento-alvo (proposta) |
| --- | --- |
| “Não sei onde se altera isto.” | `sysworkspace explain COMPONENTE` apresenta propósito, owner, fonte/destino, dependências, estado observado/conhecido, passos de alteração e recuperação. Projeção de `inspect` e documentação, sem segunda fonte. |
| “Quero editar.” | `sysworkspace edit COMPONENTE` escolhe fonte autoritativa ou apresenta opções seguras; abre no editor sem aplicar alterações automaticamente. Se não for gerido, explica em vez de modificar o destino da aplicação. |
| “Que coisas podem ser afetadas?” | `sysworkspace impact COMPONENTE` resume relações verificadas, estado e lacunas, e avisa que não são garantias completas. |
| “O que mudei?” | `sysworkspace changes` combina Git, snapshots, diff e drift **observável**, distinguindo alterações conhecidas de modificações anteriores ao último snapshot. |
| “Quero experimentar e desfazer.” | `sysworkspace checkpoint create/diff/restore` opcional, limitado aos recursos cobertos, com manifesto de cobertura, preflight/plan e autorização. Não substituir backups/Btrfs, nem prometer rollback universal. |
| “Posso limpar coisas antigas?” | `sysworkspace cleanup scan/plan` propõe candidatos com evidência, dependências, risco e destino; nenhuma eliminação ou desativação automática. |
| “Quero adotar uma configuração.” | `sysworkspace adopt COMPONENTE` prepara patch do manifesto, confirma writer/privacidade e pede revisão, sem copiar estado privado. |
| “Quero uma interface simples.” | `sysworkspace` sem subcomando pode oferecer ajuda curta/assistente opcional; completions Zsh/Bash e mensagens claras têm prioridade sobre TUI/servidor/daemon. |

As interfaces futuras **não devem renomear ou quebrar** a CLI atual sem compatibilidade e testes. Não criar duas formas concorrentes de aplicar o mesmo recurso. A experiência simples deve funcionar sem ligação à Internet ou serviços adicionais para consultas locais suportadas.

## Critérios de aceitação do fluxo diário

- Criar `~/Documents/Notas-Pessoais` ou reorganizar ficheiros de um projeto **não altera** manifestos, não aciona Git nem provoca reconciliação/limpeza.
- Um utilizador consegue responder “o que é?”, “onde se altera?”, “quem gere?”, “o que vai mudar?” e “como recuperar?” a partir da CLI/documentação quando os dados são conhecidos, **sem procurar ficheiros manualmente**.
- Uma edição local não versionada num alvo gerido continua intacta após comandos de consulta (`inspect`, `paths`, `list`, `discover`, `drift`, `doctor`, `audit`); aplicar só acontece por seleção e confirmação explícitas.
- Alterações permanentes assistidas pelo Codex atualizam a fonte correta e o registo de Git; não criam configurações duplicadas em Ansible, scripts, manifestos ou ficheiros ativos.
- O fluxo distingue **restaurar estado desejado**, **reverter transação** e **recuperar interrupção**; nunca apresenta um resultado parcial como restauro total do Fedora.
- Utilizadores e agentes conseguem identificar estados **unknown/excluded/external** e compreender quando é necessária revisão manual.
- Captura e logs não publicam segredos, dados de projetos, cofres, perfis autenticados nem caminhos privados não autorizados.
- Testes de UX usam fixtures/HOME temporário e o ambiente Fedora isolado. Não alterar rede/contas/boot/perfis gráficos ativos para demonstrar uma proposta.

## Ordem de implementação

1. **Agora:** manter a entrega principal e os seus testes/recuperações; esta página é documentação, não autorização para iniciar a UX.
2. **Antes de declarar a PR pronta:** realizar a [revisão final de consistência](FINAL-CONFIGURATION-REVIEW.md) prevista em P2.
3. **Depois:** avaliar e implementar em P3 apenas as melhorias que reduzam fricção sem sobreposição ou dependências desnecessárias. Registar decisões e propostas adiadas no backlog, sem as tratar como bloqueio da missão principal.
