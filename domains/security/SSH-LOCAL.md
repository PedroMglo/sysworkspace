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
histórica. Não lhe atribui automaticamente fragmento base, inputs, política de
ativação, endpoints privados ou autenticação. Essas revisões permanecem abertas.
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
