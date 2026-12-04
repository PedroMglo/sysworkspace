# Variante histórica DMS 2 de 22-10-2026

Inputs preservados da revisão 1825ba7162f1f91b2a41872f4af5fb59b90501d3,
integrada no histórico de main. São candidatos para a geração DMS 2 daquele
ensaio, sem targets em files.json, sem writer nem ativação automática.

O helper atual em domains/desktop/home/.local/bin/dms-session-local reconhece
layouts DBar/IslandHomeCard posteriores. Não substituir esse helper pelo antigo:
a ligação nativa do PrivacyIndicator é pré-condição do AudioPrivacy desta
variante. O plugin PerfilSync foi adotado em 04-12-2026 como fonte gerida
(`domains/desktop/home/.config/dms/plugins/PerfilSync`): é o gatilho por eventos de
`perfil sincronizar` e não escreve no daemon de energia. Relatório histórico: a revisão de origem.
Os testes de origem continuam disponíveis nesse commit, com fixtures sintéticos.
Não executar o helper desta receita contra a sessão atual sem nova revisão.
