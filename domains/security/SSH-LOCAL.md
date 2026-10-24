# SSH local por sockets gerados pelo systemd

O componente ssh-local explica o socket AF_UNIX local e o alias de template
observados na estação. São saídas voláteis da infraestrutura systemd/OpenSSH;
não são novas fontes desejadas nem ficheiros a copiar para /etc/systemd/system.
O daemon TCP e os inputs globais mantêm o [contrato SSH](SSH.md).

| Recurso / input | Responsável | Como consultar / limite |
| --- | --- | --- |
| systemd-ssh-generator | Pacote systemd, externo | RPM associa o caminho do programa; não se executa o gerador para inventariar |
| sshd-unix-local.socket | Saída dinâmica | UnitFileState/FragmentPath/Documentation e snapshot generated |
| sshd-unix-local@.service | Alias em runtime | generated --alias confirma link/target/proveniência, sem carregar uma instância |
| sshd@.service e sshd | openssh-server | Template/programa vendor; não adotar enablement ou conteúdo por associação RPM |
| systemd.ssh_auto | Arranque, externo | boot mostra ocorrências públicas selecionadas, incluindo opção sem valor; não resolve precedência |
| systemd.ssh_listen | Arranque, externo | Valores/endpoints não são recolhidos por esta integração |
| ssh.listen e credenciais SSH | Gestão privada de credenciais systemd | Não abrir, enumerar ou copiar credenciais para inventariar o gerador |
| Configuração/chaves de autenticação | OpenSSH e gestão privada | Includes/Match/identidades conservam os limites do guia SSH |

## Porque existem

O [manual v259](https://raw.githubusercontent.com/systemd/systemd/v259/man/systemd-ssh-generator.xml)
documenta geração condicionada à presença de sshd e à política automática.
O socket local permite comunicação SSH no próprio anfitrião por AF_UNIX, sem
constituir uma porta TCP. VM/container e pedidos adicionais têm outros casos.
Isso não dispensa autenticação nem prova a segurança de todos os listeners.

O [código v259](https://raw.githubusercontent.com/systemd/systemd/v259/src/ssh-generator/ssh-generator.c)
reutiliza um template sshd@.service existente através de alias; caso contrário
pode gerar um template próprio. A observação nativa em 22-10 confirmou
/run/systemd/generator/sshd-unix-local@.service → /usr/lib/systemd/system/sshd@.service.
Este é o alvo do link observado, não prova dos bytes carregados pelo gestor.
O socket tem Documentation=man:systemd-ssh-generator(8); a versão upstream revista
explica esse contrato, sem provar o histórico de execução do binário Fedora.

SourcePath vazio não significa ausência de inputs. Não há um ficheiro único
equivalente ao fstab: o gerador combina programa/pacotes, argumentos, ambiente
de virtualização e credenciais. O catálogo liga o alias ao template por evidência
datada e conserva essas responsabilidades externas, sem inventar configuração.

## Autoridade da implementação e reprodução isolada

inspect das duas unidades mostra implementation.authority ligado ao componente
ssh-local e ao repositório público systemd/systemd. As referências de código e
manual estão fixadas por commit/hash em manifests/catalog.json. A fonte é o
contrato upstream v259; não comprova os bytes do binário Fedora ou a execução
histórica. Criação e ativação têm agora contratos explícitos revistos abaixo;
inputs, política efetiva, endpoints privados e autenticação conservam os seus limites.
A relação de alias observada continua independente, sem herdar o provider RPM
do target como proprietário do alias volátil.

```sh
sysworkspace test --environment vm --scenario ssh-generator --json
sysworkspace test --environment vm --scenario ssh-generator --execute
```

O plano não executa testes. O ensaio disponível usa um boot descartável, guardas
Fedora/DMI/marcador e SELinux enforcing; só os inputs sintéticos entram no gerador
em Bubblewrap dentro da VM. Contrasta auto ligado/desligado e pedidos adicionais
por cmdline/credencial fixture, sem ativar essas unidades. Consulta o socket e o
alias que o boot limpo criou. Não lê credenciais reais ou modifica políticas da
estação. [Isolamento e dependência partilhada](../../automation/testing/VM.md#geração-de-ssh-local-e-inputs-privados-sintéticos).
Os resultados datados ficam em [VALIDATION](../../docs/VALIDATION.md).

## Contratos de criação e ativação

systemd-ssh-generator é a autoridade do contrato de criação do socket local.
add_local_unix_socket chama write_socket_unit para publicar o fragmento suportado.
systemd-ssh-generator é a autoridade do contrato de criação do alias local.
make_sshd_template_unit liga o nome local a um template adequado ou ao fallback
gerado pelo próprio programa. Isto descreve o código fixado, não o criador
histórico de um ficheiro nativo ou o provider do target OpenSSH.

systemd-ssh-generator é a autoridade do contrato de ativação do socket local.
O caminho automático depende de arg_auto e da disponibilidade de sshd; o código
cria a ligação sockets.target.wants. O contrato systemd.socket é a autoridade da
ativação por ligação do template local. Accept=yes usa o template de mesmo nome,
conforme o [manual fixado](https://raw.githubusercontent.com/systemd/systemd/9ca433482f2281d71718718705ca8cd3bf562ad6/man/systemd.socket.xml).

O socket do contrato pode instanciar o template local ao aceitar uma ligação.
A relação may-instantiate, scope reviewed-socket-contract e effective=false,
descreve esse caminho condicionado à ausência de overrides de Accept/Service.
Não acrescenta Requires/Wants entre as duas unidades ou membros de aplicação.

O ensaio VM acrescenta uma única ligação ao socket AF_UNIX do boot limpo.
Recebe só a identificação SSH, observa a instância/alias e fragmento vendor,
fecha a ligação e confirma o fim da instância própria. Não envia identificação
de cliente, utilizador, palavra-passe ou chave. Só essa instância pode ter o seu
failed state limpo; esse reset não incide noutras unidades e os quatro fixtures
mantêm-se sem ativação.
As credenciais pessoais e o socket do anfitrião ficam fora do ensaio.

As relações unit-fragment-authority e unit-activation-authority usam estas fontes
por commit/hash, com reviewed-project-contract e effective=false. A revisão
contratual do alias não declara enablement ou autenticação pretendidos, nem herda
a origem RPM do target. O socket gerado conserva a revisão dos inputs separada:
SourcePath continua não reportado. Os contratos não verificam conteúdo, overrides,
execução histórica, todos os pedidos possíveis ou política efetiva da estação.

## Preservação dos inputs nativos

generated_inputs/ssh-local em capture-policy.json toma uma decisão administrativa:
conservar os inputs de arranque e as credenciais systemd na gestão nativa/privada
existente. O gerador define a interpretação; não é dono dos valores escolhidos
pelo administrador ou injetados pelo ambiente. A decisão não identifica quem os
criou historicamente, nem declara listeners, chaves ou enablement pretendidos.
Os contratos públicos fixados acima identificam os mecanismos; valores e origens
efetivos continuam por verificar. Não se lêem nem enumeram credenciais.

inspect mostra generated_input_preservation_review, com input_reference para este
componente, native_sourcepath=not-reported e effective=false. Não há input_path,
fonte Git ou relação generated-from inventados. Auth/OpenSSH e a recuperação das
identidades continuam separados. A revisão genérica de fragmento/ativação conserva
o seu limite generated-input-review; a decisão específica documenta a preservação
administrativa, sem afirmar configuração nativa completa.

A projeção exige a unidade exata, metadata completa/fresca no snapshot, associação
do gerador a systemd e os três contratos externos de implementação/criação/ativação.
Fonte ou ativação declarativas da saída, outro writer lexical nos caminhos do
componente ou ausência de evidência impedem o fecho. A comparação não resolve
aliases físicos, outros paths ou conteúdo nativo. Retirar a decisão reabre só a
revisão do socket; o schema de observação, grafo e seleção de deployment não mudam.
O tipo novo exige código/dados atualizados juntos; o leitor anterior recusa-o antes
do inventário, sem tentar gerir ou capturar inputs privados.

Numa instalação nova, instalar só os pacotes escolhidos e rever os inputs nativos
de boot/SSH e todos os pedidos adicionais com o respetivo responsável. O Git não
recupera credenciais ou parâmetros privados ausentes. Não usar esta decisão como
instrução para ligar/desligar o socket. Backups privados, acesso de recuperação e
validação de autenticação/listeners precedem qualquer futura mudança crítica;
rollback do catálogo não recupera esses inputs nem muda o sistema carregado.

## Consultar e validar

```sh
sysworkspace inspect ssh-local --json
sysworkspace paths ssh-local
sysworkspace dependencies ssh-local --mermaid
sysworkspace generated --alias 'sshd-unix-local@.service' --json --check
sysworkspace boot --json
```

generated normal continua limitado aos nomes listados como generated; o alias
está listado como alias e exige consulta explícita. --alias usa uma listagem
systemctl exata, lstat/readlink em três diretórios generator explícitos e consulta
RPM do alvo vendor público. Recusa candidatos em várias fases, pais redirecionados,
links privados/relativos, alvos em symlink, ownership/tipos/permissões inesperados
ou mudança do link durante a observação. Não lê corpos de unidades, ambientes,
credenciais, HOME ou dados de workloads. Não executa o target, sshd ou o gerador.

--scope user usa a conta atual e representa o runtime-dir simbolicamente no
relatório. --output guarda JSON privado 0600. --check exige a observação e associação
RPM suportadas completas; falhas são unknown, não ausência. --alias --write é
recusado: esta leitura não substitui a baseline de geração. O inventário normal
e o seu schema permanecem. Não resolve precedência efetiva, máscaras/drop-ins ou
listeners em uso, nem valida bytes, autenticação ou acesso.

## Alteração, reprodução e recuperação

Para reproduzir o comportamento suportado, conservar os pacotes/inputs nativos
revistos e deixar systemd gerar as saídas no arranque/recarga apropriados. Este
componente não acrescenta openssh-server como requisito pessoal. A presença da
instalação observada e a intenção de ativação têm revisões separadas.

Se for necessário mudar a política, rever os inputs e todos os listeners,
incluindo pedidos adicionais privados, antes de definir uma fonte persistente.
Não editar/copiar o alias ou o fragmento volátil como solução de deployment.
Não usar desativação de ssh_auto como substituto de rever ssh_listen/credenciais;
a documentação distingue a lógica automática dos pedidos adicionais.

As consultas não têm apply/rollback. Alterações de boot ou OpenSSH seguem os
gestores/procedimentos respetivos e acesso de recuperação, sem expor credenciais.
Reverter um catálogo/relatório não altera o estado carregado. Não houve mudança
de autenticação, listeners, serviços ou boot nesta revisão.

## Evidência de 22-10-2026

O socket foi observado como generated com referência man ao gerador systemd.
O alias foi listado como alias, root:root, apontando para o template regular
vendor; RPM associou programa gerador a systemd e template/sshd a openssh-server.
A nova consulta e o launcher global a partir de /tmp concluíram com complete=true.
O runtime selecionado não tinha ocorrências ssh_auto; não se inferiu daí uma
política completa nem se leram credenciais ou parâmetros de endpoints.

A fonte 8e025c969290c19d4a2aadbade3355842b51e0ac passou 1326 testes nativos,
Fedora 44 com 26 skips e scanners. Doze testes novos cobrem aliases, fases,
ownership/tipos, redirecionamentos, mudanças, privacidade, CLI e argumentos boot.
[Resultados e limites](../../docs/VALIDATION.md#ssh-local-gerado-e-aliases-runtime--22-10-2026).
