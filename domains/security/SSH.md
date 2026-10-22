# SSH do anfitrião: fontes e limites

`sysworkspace inspect ssh`, `paths ssh` e `dependencies ssh` reúnem o daemon,
a observação datada e as localizações convencionais. O componente é EXTERNAL:
OpenSSH interpreta os inputs, RPM fornece ficheiros vendor e as ferramentas
Fedora gerem crypto-policies. Overrides administrativos ainda precisam de
revisão; não existe uma política SSH desejada nova neste repositório.

O [SSH local AF_UNIX](SSH-LOCAL.md) tem um componente próprio: explica a geração
systemd e o alias de template, sem confundir esses outputs com configuração
persistente ou inferir listeners TCP a partir do socket local.

| Localização | Responsabilidade / limite |
| --- | --- |
| /etc/ssh/sshd_config | Input global registado no openssh-server; associação RPM não prova bytes, origem histórica ou intenção de overrides. |
| /etc/ssh/sshd_config.d | Inputs Include. A lista do RPM não prova presença, ordem efetiva ou conteúdo de todos os ficheiros. |
| /etc/crypto-policies/config | Seleção nativa Fedora; a observação DEFAULT não é adotada como requisito. |
| /etc/crypto-policies/back-ends/opensshserver.config | Backend gerado por crypto-policies; não copiar como segundo input autoritativo. |
| sshd.service | Fragmento vendor, eventuais drop-ins e estado systemd; ativação observada não declara enablement desejado. |

Em 21-10-2026, openssh-server 10.2p1-14.fc44 registava o input global, os nomes
40-redhat-crypto-policies.conf/50-redhat.conf e o fragmento vendor sshd.service.
A unidade estava loaded/active/enabled. O input global root:root 0600 e a
listagem de sshd_config.d não eram legíveis. Não se conclui ausência de overrides.
Crypto-policies 20251128-3.git19878fe.fc44 regista a seleção e o backend; o symlink
observado deste último não foi seguido/capturado. Precedência e política completa
carregada pelo daemon não foram demonstradas. Chaves privadas do host/conta,
authorized_keys, known_hosts, identidades e credenciais ficam fora da recolha.

## Consultar

```sh
sysworkspace inspect ssh --live --origins --json
sysworkspace paths ssh --json
sysworkspace audit --probe ssh_policy --json
```

O auditor delega em sshd -T e exporta só onze campos escalares selecionados,
omitindo paths de chaves, comandos autorizados, utilizadores e ambiente. Seleção
vazia, ambígua, malformada ou acima do limite fica unavailable. Múltiplos Port
são SSH legítimo, mas exigem extensão explícita do schema antes de publicar essa
observação; não escolher silenciosamente o último. Uma leitura incompleta não
substitui a baseline privilegiada publicada.

O [manual OpenSSH](https://man.openbsd.org/sshd) distingue dump -G de teste -T;
o segundo inclui verificações adicionais de configuração/chaves. Ambos terminam
sem iniciar o daemon. A versão instalada exige -T para contexto -C. O
[manual sshd_config](https://man.openbsd.org/sshd_config) descreve Include e Match.
O auditor não fornece -C: os campos não representam todas as combinações de
utilizador, origem, endereço local ou condições Match. Não provam bytes carregados
por um processo antigo, portas expostas, firewall ou autenticação real.

O lote privilegiado existente usa comandos fixos e autenticação local explícita.
A primeira tentativa ficou indisponível sem frontend configurado. A atualização
posterior de 21-10 completou as cinco sondas com Seahorse nativo; os onze campos
SSH e restantes metadados coincidiram com a baseline de 20-10. A observação revista
recebeu a data nova, sem promover valores a intenção. Isto é leitura da configuração
interpretada pelo comando, não prova dos bytes carregados no daemon já ativo nem
dos contextos Match. Não alterar permissões/sudo/Polkit para contornar uma recusa.

## Alterar, recuperar e validar

Para gerir um override global, definir primeiro fonte neste domínio, destino
Linux e grupo opt-in no manifesto system, com um único gestor. Rever configuração
completa com OpenSSH nativo, plano, backup e acesso de recuperação antes de qualquer
aplicação autorizada. O catálogo não instala estes caminhos EXTERNAL. Um teste
isolado de fragmento não substitui a validação dos Includes/Match do conjunto.

Manter acesso administrativo alternativo durante alterações. Repor inputs e
recarregar o daemon são operações distintas; rollback Git não repõe configuração
carregada. Identidades têm backup privado, e crypto-policies conserva ferramentas
próprias. O procedimento concreto de recuperação SSH da estação ainda exige
validação; não se ensaia corte de acesso na rede ativa.

test_ssh_policy.py usa OpenSSH 10.2p1 em Bubblewrap: /usr read-only, ambiente limpo,
sem rede/HOME/sockets do host, passwd sintético e chave efémera só no diretório
descartável. Confirma dump global, diferença de Match User, omissão de campos
privados e recusa de vários Port no schema atual. Não abre porta ou lê chaves
reais. Omite-se o ensaio quando faltam ferramentas; fixtures comuns mantêm os
testes de publicação/privacidade. Esta prova não valida a política SSH ativa.
