# Seguimento P0 #29 — 21-11-2026

A leitura dos 16 issues abertos identificou um único P0: #29. O #45 continua
adiado nas operações que exigem o SSD externo, ausente nesta sessão.

O proprietário confirmou nesta sessão que já testou com sucesso os dois casos
restantes: login gráfico apenas com YubiKey e TTY apenas com palavra-passe sem
chave. Em conjunto com as confirmações anteriores, a matriz de login real está
completa. Esta é evidência reportada pelo proprietário; não uma nova execução
de login/reboot pelo agente. A data de cada ensaio físico não foi fornecida.

O guardião read-only scripts/authentication.py passou na estação: perfil próprio,
feature alternativa, origin/appid estáveis e delegação dos quatro serviços.
Não se alteraram PAM, inscrições, credenciais ou sessões do anfitrião.

RESTORE aponta agora ao commit corretivo publicado 0f96105, com verificação de
ancestralidade antes da aplicação e guardas de conteúdo/preview separados.
AUTHENTICATION corrige três descrições obsoletas: seis inputs; system-auth aceita
password sem inscrição; três casos positivos no ensaio pamtester. Os resultados
históricos de outubro continuam identificados como anteriores ao P0.

A repetição da VM e a prova de recuperação em media independente não são
substituídas pela confirmação de login. Só declarar essas etapas após execução.
A causa histórica específica da recusa da password antiga continua sem prova,
como documentado na RCA; não atribuir ao utilizador nem ao SSD.

## Validação deste seguimento

28 testes dirigidos passaram: authentication_policy (5), vm_authentication e
vm_auth_packages (15), vm_pam_behavior (8). scripts/check.py e diff --check
passaram; preview nativo válido sem ativação. A nova VM não chegou a arrancar:
KVM indisponível nesta sessão; em TCG, o controlador recusou a ausência do checksum
assinado da imagem no cache isolado (run bcb03c379742454d8eefe608df6571eb).
Não se obteve imagem nova nem se declarou sucesso de VM. O issue conserva a
validação em VM e a cópia independente como pendências; a matriz física está
confirmada pelo proprietário.
