# Produção: dados direto da API da Suri

Desde 14/12/2026 o site (branch `main`) usa os dados da API da Suri. O workflow `.github/workflows/suri-diario.yml` roda todo dia às 05:41 (Fortaleza), busca os atendimentos, gera `data.enc.json` + `consulta.enc.json` e publica na `main`. Para atualizar na hora: Actions > "Suri - atualização diária (produção)" > Run workflow.

Regras (iguais ao painel da Suri): só etapas encerradas, contadas no dia do encerramento; tempos em horário de atendimento. Orleandro e Priscila ficam fora (lista ATENDENTES no build.py).

A versão anterior (CSV exportado manualmente) está guardada na branch `backup-producao-csv`.

---

# Homologação: dados direto da API da Suri

Esta branch (`homologacao`) NÃO altera o site em produção (branch `main`).
O workflow `.github/workflows/suri-homologacao.yml` busca os atendimentos na API da Suri, gera `data.enc.json` e `consulta.enc.json` e grava **só nesta branch**.

## Segredos (GitHub > Settings > Secrets and variables > Actions > New repository secret)
| Nome | Valor |
|---|---|
| `SURI_URL` | Endpoint do chatbot (Portal da Suri > Configurações > campo *endpoint*) |
| `SURI_TOKEN` | Token do chatbot (Portal da Suri > Configurações, logo acima do endpoint) |
| `USUARIOS_JSON` | Conteúdo inteiro do arquivo `usuarios.json` do seu PC |

## Como rodar
Actions > "Suri - homologação" > abra a última execução > **Re-run all jobs**. Ou edite o arquivo `homologacao.trigger` na branch (qualquer alteração dispara).
Para só olhar a estrutura dos dados, sem gerar nada, crie a variável (Variables) `SURI_DIAG` = `1`.

O log mostra apenas contagens por mês e tipos de campos, nunca nomes, telefones ou documentos.
