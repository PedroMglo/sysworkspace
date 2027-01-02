# Histórico sem fontes instaláveis

As configurações pré-DMS deixaram a árvore ativa: não tinham referências em
manifestos e os antigos scripts de rollback não são o gestor atual. O histórico
continua disponível no commit `6ae1f3519083333f4d6533422056f29c4d0c3381`
(`archive/legacy-home/`). Não reintroduzir estes executáveis em novos restauros.

O mesmo commit preserva os candidatos exclusivos da Knowledge Base pessoal
retirada (`domains/networking/pdkp-gpu/` e `tests/fixtures/pdkp-gpu-netfilter.py`).
A remoção do Git não para nem elimina serviços, dados, tabelas ou bridges
instalados; verificar dependências e autorizações no host conforme #82.
As integrações atuais do Model Pool em `domains/networking/hosts/contabo-vps/`
permanecem intactas, incluindo nomes históricos de bridges que continuam em uso.
