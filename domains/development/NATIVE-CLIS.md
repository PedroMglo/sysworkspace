# CLIs globais: instaladores nativos e links da conta

Claude Code, Codex e Hugging Face têm métodos próprios de instalação. O componente
native-clis reúne os três lançadores e a receita de candidato Claude. A decisão
em capture-policy.json preserva apenas cada link global da conta, sem novo writer,
provider inferido ou requisito de instalação. Os destinos e dados das aplicações
continuam sob o procedimento externo; projetos conservam ambientes e workloads.

```sh
sysworkspace inspect native-clis --json
sysworkspace paths native-clis --json
sysworkspace inspect binary:claude --json
sysworkspace inspect binary:codex --json
sysworkspace inspect binary:hf --json
sysworkspace prepare claude-native --rpm FICHEIRO
```

As consultas usam observações datadas. paths separa entradas observadas de fontes
de deployment; os caminhos convencionais da vista não comprovam presença atual.
Uma política de link só revê account-local-bin, symlink, destino não inspecionado
e provider não confirmado. Uma decisão antiga de ficheiro regular não passa a
aceitar links. Alvos declarados, aliases, outros locais ou metadados incompatíveis
não ganham outro gestor. A falta de metadados mantém a revisão pendente.

## Claude Code

O [contrato nativo](https://code.claude.com/docs/en/setup) gere ~/.local/bin/claude
como link para versões sob ~/.local/share/claude/versions. O instalador e as
atualizações mantêm essa seleção; não a fixar com outro symlink HOME concorrente.
Uma versão nova pode legitimamente mudar o link, sem ser drift persistente.

Em 24-10, o link selecionado apontava para 2.1.293. O ELF regular 0755 da conta,
252755128 bytes, coincidiu com o SHA256 publicado no manifesto dessa release.
A assinatura destacada do manifesto passou em GnuPG isolado, usando a chave
publicada e o fingerprint primário 31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE conferido
na documentação. O diretório GnuPG temporário foi removido; o keyring pessoal e
a YubiKey não foram usados ou alterados. Isto identifica os bytes selecionados,
sem provar instalador histórico, comportamento ou recuperação nativa.

A [receita](recipes/claude-native.json) permite conferir um ficheiro fornecido
por tamanho/hash, sem o executar ou instalar. A prova real usou o ELF nativo;
um HEAD público confirmou o tamanho, sem download completo. prepare conserva
signature_verified=false: não verifica a assinatura do manifesto. Para essa
validação separada, seguir o procedimento GnuPG oficial, conferir o fingerprint
e usar um keyring temporário dedicado, nunca importar automaticamente para o
keyring pessoal. A verificação datada não garante disponibilidade futura.

Para alterar o programa, rever a origem/versão e efeitos do instalador antes de
executar a operação nativa. Preservar separadamente o lançador, os bytes públicos
da versão anterior e atributos em backup privado revisto. Para recuperar, conferir
o artefacto anterior e o contrato nativo do link; uma cópia do link não contém o
programa. Não ensaiar atualização/downgrade durante inventário ou numa sessão em uso.
Os journals HOME/system não restauram esta instalação. ~/.claude, contas, hooks,
sessões e configurações de projetos têm gestão separada; não os copiar integralmente.

## Codex

A [documentação oficial OpenAI](https://learn.chatgpt.com/docs/codex/cli) descreve
instalação standalone e npm. A entrada selecionada da conta aponta literalmente
para ~/.codex/packages/standalone/current/bin/codex. Não se percorreu current ou
o restante .codex; destino final, versão e bytes permanecem não verificados.
Esse layout observado não prova qual instalador criou o link.

**Método escolhido (04-12-2026): standalone.** É o que o PATH da estação usa
(`~/.codex/packages/standalone/…/bin/codex`) e o único que uma conta sem sudo
reinstala. O ensaio de reinstalação em VM mostrou que `npm install --global
@openai/codex` falha como utilizador (EACCES em `/usr/local`); por isso o pacote saiu
de `manifests/tooling.json`. Reinstalar com o instalador oficial e iniciar sessão:

```sh
curl -fsSL https://chatgpt.com/codex/install.sh | sh
codex --version
```

O npm antigo em `/usr/local/lib/node_modules/@openai/codex` (instalado como root)
continua no PC, sem precedência no PATH; removê-lo exige autorização explícita. Manter as fontes
de preferências já declaradas nos seus gestores; retirar esta decisão não as apaga.
Não copiar .codex recursivamente: credenciais, memória privada, histórico e
identidades ficam locais. Este procedimento não certifica rollback de versões
standalone ou reconstrução do estado privado da conta.

## Hugging Face

O [guia oficial](https://huggingface.co/docs/huggingface_hub/guides/cli) descreve
instalador standalone e atualização segundo o método instalado. O instalador
público revisto em 24-10 usa .hf-cli/venv e expõe o comando por link; a entrada
selecionada é coerente com esse layout. O script foi lido, nunca executado.
Não se abriu o venv, importou pacote, executou hf/uv/pip ou leu autenticação.
Versão, bytes e instalação histórica continuam não confirmados.

O huggingface_hub Python user já declarado é uma responsabilidade diferente do
venv standalone. Modelos, datasets, caches, tokens, jobs cloud e ambientes dos
projetos não são adotados aqui. Não executar env/auth/version, scans de cache ou
operações remotas para provar esta classificação. Overrides podem mudar os caminhos.

Para alterar ou recuperar a instalação global, rever a versão/fonte e o método
que o gestor nativo vai usar. O instalador pode também escrever skills globais;
rever esses efeitos e preparar backups antes de o executar. Um dry-run genérico
do sysworkspace não simula esse script. Não copiar o venv como ambiente desejado;
recuperação do programa, do link e da autenticação são operações distintas, não
provadas por esta revisão. Tokens e dados usam mecanismos privados próprios.

## Compatibilidade e limites

O campo entry_type=symlink é opt-in no contrato existente de preservação. Os
casos de ficheiro regular mantêm as regras anteriores. Código e novas decisões
devem atualizar/reverter juntos: leitores antigos recusam o campo extra em vez
de seguir o link ou o interpretar como ficheiro gerido. Retirar a política reabre
as três revisões, sem alterar observações, instalações ou preferências.

Esta é uma decisão administrativa sobre lançadores selecionados, com histórico
desconhecido aceite. Não declara reconstrução automática dos programas, prova de
recuperação nativa, integridade permanente ou autoria de configurações. A comparação
do manifesto Claude é uma evidência separada e não se estende a Codex/HF.
