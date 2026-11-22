# PIF M1 — corrigir provisionamento cursor antes da entrega

Revisão owner do planoSHA256 5caff0ca73f4f2d0d0925b236987fa4f361a241e088160f943a618ced6c9d5e5.
Operador local SHA256 4a6f9a6258918b1e9df4ff0140e92cfff82c051ac8a839ca2329ec16d853745d, em cursor-correction.py privado PIF.
Contrato final9a5f7c7dbe060650f5b5f8427d9336448ad756ce1fb00fb386d4dfad1b0007b5;
contrato inicial652f2058ce9894be665d648e1a883da12d1bb81173fd2f3102cbb8dde4a3b8a8 preservado.

Core0.13.2 já retomado, imagens/TLS/grants/14perfis anteriores conferidos.
A primeira validação M1 recusou corretamente connector_poll_requires_cursor_profile:
o manifesto inicial omitiu mode=poll/polling nas12fontes de velas. Nenhum job,
pipeline ou cursor foi criado com estas refs e nenhum handoff READY foi enviado.
Doze planos DEV isolados do contrato corrigido PASS;0source reads, sem adoçãoQA.
Não alargar capacidades nem alterar o core para aceitar a configuração errada.

Criar12refs novas imutáveis com sufixo.poll.v1 e desativar as12candidatas snapshot
preservando os seus configs/histórico. Demais35conexões permanecem byte-idênticas:
47refs ativas/expostas no conjunto final,12candidatas antigas inativas. Mesmo
servidor/origem/ações/símbolos/timeframes/janelas/budgets e sinks previstos.
Polling:partição exata do símbolo,initial_cursor=null,replay=true,ack=false,
ordering=monotonic,max_events=1000;max_requests=2(clock+1page),200req/diaUTC e
50000000bytes/dia partilhados. Sem holdout/Home, ordens, custos ou novas fontes.

Operação antes de primeira entrega: lock oficial PIF, runtime13.2 verificado,
role control runtime mínima; plano fixa hash do estado de rotação e IDs exatos
dos quatro principais M1. Recusar histórico de runs/pipelines/cursor que use
as candidatas ou colisão/adopção de ref nova. Journal e backups privados antes
de mutações. Inserção e desativação das refs em transação; marker de correção
separado, sem reescrever o marker/manifesto original nem tags/releases.

Revogar apenas os2stream_runner e2autoresM1 recém-emitidos/não entregues, após
conferir ausência de trabalho. Não modificar os grants destas identidades: emitir
novas com remoção das6fontes candidatas e inclusão das6poll de cada projeto.
Scopes/quantidades mantidos:35refsdev e12prospective, stream_runner4scopes e
autor2scopes/24h/nãoautorrenovável. Preservar14perfis anteriores e autor antigo.

Apenas as2entradas M1 em estado inicial(generation0,semretired/pending) podem ser
retiradas do estado de enroll, depois das revogações e confirmação dos estágios
novos. Usar ServiceBackend.issue/revoke e Rotation.enroll(extend=True) oficiais
para publicar os substitutos, com canonicaltokenfiles atómicos. Conferir igualdade
integral das14entradas restantes. AutoresM1 publicados em paths próprios0600.
Não é mudança de grants por rotação automática; é reprovisionamento owner
explícito e limitado antes de entrega, com IDs/plano/audit vinculados.

Se interrompido: manter journal/stages/backups e retomar só o mesmoSHA. Não
reemitir cegamente, apagar evidência ou reativar token antigo. Guardas de uso
recusam a operação após qualquer pipeline/run/cursor, exigindo revisão owner.
Nenhuma alteração deDDL/CA/HBA/network/imagem, nenhum novo checkpoint ou restart.
O checkpointed55... da janela13.2 permanece; não repetir backup/ensaios reais.

Após correção, conferir catálogo/20plans autenticados e negativas com os novos
principais; entregar manifesto final e refs efetivas,0pipelines pelo owner e
aceitação de domínio pendente no consumidor. Publicar recibo sanitizado e o
procedimento/hash do operador na release. Timer de rotação fica suspenso até
main13.2 e unitPython13.2 conferidos, como na review c16d6f5.
