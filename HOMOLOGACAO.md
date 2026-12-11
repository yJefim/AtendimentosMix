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
