# Ferramentas globais nativas e validadores do projeto

Gitleaks procura segredos nos inputs selecionados; Actionlint valida workflows
GitHub Actions, podendo consultar ferramentas auxiliares como ShellCheck. Os
[procedimentos Gitleaks](https://github.com/gitleaks/gitleaks/blob/v8.30.1/README.md)
e [Actionlint](https://github.com/rhysd/actionlint/blob/v1.7.12/docs/install.md)
disponibilizam binários por release. Os nomes globais observados não provam quem
os instalou, onde são usados ou que configuração carregam.

## Autoridade e evidência

A decisão administrativa vive apenas em manifests/capture-policy.json, executables:
preservar as entradas regulares executáveis em HOME/.local/bin/actionlint e gitleaks
como manuais, com origem histórica desconhecida aceite. Não são requisitos de
reconstrução global nem fontes HOME. Configuração de scans e workflows dos projetos
permanece nos respetivos repositórios; não se recolhem ficheiros privados de regras,
reports, inputs ou overrides do ambiente.

Em 24-10-2026, uma leitura limitada aos dois ELF regulares, sem executar programas,
comparou os bytes com binary_sha256 de requirements/native-tools.json: ambos
coincidiram. As referências eram Gitleaks 8.30.1 e Actionlint 1.7.12. A leitura
recusou pais/entradas symlink, escrita por grupo/outros e ficheiros acima de 30 MB;
identidade, tamanho e metadados foram conferidos antes/depois. Não identifica o
instalador, autentica a origem histórica ou prova o estado atual noutra data.
Os hashes, versões e URLs de candidato continuam no lock, sem segunda receita.

Os validadores **deste projeto** usam as cópias verificadas em .cache/security-bin,
preparadas por scripts/security_setup.py. O lock é autoridade dessa dependência
de desenvolvimento; não passa a ser a versão desejada das duas cópias globais.
Não se copia a cache para HOME nem se redireciona o scanner dos hooks para PATH.
[Preparação e gates existentes](../../docs/SECURITY.md).

## Consultar, alterar e validar

```sh
sysworkspace inspect binary:gitleaks --json
sysworkspace inspect binary:actionlint --json
sysworkspace paths binary:gitleaks --json
sysworkspace coverage --pending --json
```

manual_entry_preservation_review distingue a decisão do provider e dos writers
de ficheiros. A revisão só cobre localizações selecionadas, com entrada regular
executável e sem provider ou writer declarado concorrente. Um novo local, symlink,
permissão desconhecida, provider ambíguo ou observação em falta mantém a parte
correspondente por rever. Não se altera manager=none, classificação OBSERVED,
declarative=false ou origem histórica do recurso-nome.

Para mudar os validadores do repositório, rever o lock, os hashes upstream, os
controlos CI e o procedimento de segurança existente. Para mudar deliberadamente
uma cópia global, primeiro identificar consumidores e configuração, escolher
artefacto fixado e verificar arquivo/membro, compatibilidade Linux/arquitetura,
licença e método de autenticação da origem. Rever a operação concreta e guardar
uma cópia privada verificável do executável anterior e seus atributos antes de
qualquer substituição. O catálogo não faz essa instalação, download ou scan.

Comparar bytes não exige executar o programa. Uma validação comportamental futura
deve usar fixtures públicas e HOME/PATH controlados num ambiente isolado; não
executar scans de HOME ou de outros projetos para descobrir a ferramenta. A
presença de flags dry-run/version não garante ausência de efeitos de um binário.

## Recuperação e instalação nova

O bootstrap de um clone limpo prepara a cache do próprio projeto pelos mecanismos
já testados; não necessita destas duas cópias globais. Uma instalação global futura
é uma decisão separada. Só recuperar uma cópia global a partir de backup verificado
ou candidato fixado revisto, mantendo o destino anterior recuperável até validar
consumidores. Respeitar dono, modo e atributos do destino; interromper se houver
um symlink, escrita concorrente, gestor de pacotes ou outro proprietário inesperado.

Não há transação HOME/system nem rollback automático para estas instalações
manuais; recuperar uma cache de teste não recupera o executável global. Scans,
relatórios, configuração privada, regras dos projetos e efeitos de uma execução
não são revertidos por trocar o binário. A recuperação nativa e os consumidores
continuam não provados. Retirar a decisão do manifesto reabre a triagem sem
modificar a máquina; não autoriza remover as entradas ou alterar hooks/assinatura.

## ShellCheck e Trivy — 24-10-2026

As duas entradas HOME/.local/bin/shellcheck e trivy têm decisões próprias em
capture-policy.json. São preservadas sob administração manual, com origem
histórica desconhecida aceite e sem requisito de reinstalação global. A leitura
nativa selecionada encontrou dois ELF regulares da conta, não graváveis por
grupo/outros, com metadados estáveis durante a leitura; RPM não reportou os
pacotes ShellCheck ou trivy instalados. Isso não identifica o instalador ou
todos os consumidores. Não se executaram esses programas para inventário.

A cópia ShellCheck coincidiu byte a byte, por SHA256, com o membro regular
shellcheck-v0.11.0/shellcheck da [release oficial 0.11.0](https://github.com/koalaman/shellcheck/releases/tag/v0.11.0).
O arquivo gzip teve tamanho e digest conferidos com os metadados públicos do
asset; o membro foi lido sem extração. Não se validou assinatura do publisher
ou origem histórica. Os dois hashes e o path do membro vivem apenas no lock
requirements/native-tools.json, que é autoridade da dependência do projeto,
sem fixar a versão desejada da cópia global.

Os gates do sysworkspace usam agora ShellCheck verificado na sua cache, para
Actionlint e para os scripts, mantendo argumentos/severidade. A preparação usa
o instalador do projeto existente e não modifica HOME/.local/bin. Uma instalação
RPM global continua uma decisão separada, apropriada quando o utilizador a quer
para outros fins. Uma cópia global existente não substitui o lock do clone.

[Trivy](https://github.com/aquasecurity/trivy/blob/main/README.md) suporta alvos
como imagens, filesystems e repositórios; isso não demonstra o uso deste ELF.
Nesta revisão não se identificou versão, artefacto, configuração ou consumidores.
Trivy não passa a ser dependência dos validadores do sysworkspace. Regras,
relatórios, bases/cache, credenciais e scans de cada projeto permanecem nesse
projeto; não abrir stores privados, montar sockets de containers, descarregar
bases ou executar scans para descobrir o anfitrião.

```sh
sysworkspace inspect binary:shellcheck --json
sysworkspace inspect binary:trivy --json
sysworkspace paths binary:shellcheck --json
```

Para alterar/recuperar as cópias globais, seguir a revisão de consumidores,
backup com atributos e candidato fixado descrita acima. O [procedimento upstream
Trivy](https://trivy.dev/docs/latest/getting-started/installation/) oferece opções
de instalação/verificação, mas não é uma receita ou promessa de compatibilidade
para os bytes locais. Nenhum candidato Trivy foi fixado ou instalado nesta etapa.
Trocar um binário não recupera bases, relatórios, regras, dados ou efeitos de scans.

Para alterar a dependência de desenvolvimento ShellCheck, atualizar código/lock
em conjunto, verificar o asset e preparar a cache antes dos gates. O bootstrap
anterior não suporta member com prefixo quando precisa de descarregar o arquivo;
usar o código revisto. Recuar a dependência exige repor código/lock compatíveis e
preparar novamente a cache; não é rollback do programa global. Não mudam os
journals, locks, payloads ou procedimentos HOME/system.
