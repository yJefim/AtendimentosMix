# Painel de Atendimento (acesso restrito)

## Como funciona a segurança
Os dados ficam **criptografados** (AES-256) em `data.enc.json`. O site só consegue abri-los com um usuário e senha
autorizados. Mesmo que o repositório/site seja público, sem a senha o arquivo é ilegível.
- Use senhas longas (10+ caracteres, de preferência uma frase): quem baixar o arquivo pode tentar adivinhar a senha offline.
- Quem já abriu o painel pode ter copiado os dados. Para retirar um acesso, rode `build.py` de novo sem essa pessoa e publique o novo arquivo.
- **Nunca envie `dados.csv` ao GitHub** (o `.gitignore` já bloqueia). Só `index.html` e `data.enc.json` vão para o repositório.

## Atualizar os dados (todo mês)
1. Abra o DAX Studio conectado ao seu modelo, rode `consulta.dax` (traz data, atendente, sistema, motivo, atendimentos, promotores, detratores e notas 1-5) e exporte para `dados.csv` nesta pasta (Home > Output > File > Run).
1b. Rode também `consulta_tempos.dax` (mesmo caminho) e salve como `tempos.csv` na mesma pasta (alimenta a aba Tempos).
2. `pip install cryptography` (uma vez) e depois `python build.py` — informe usuários e senhas (as senhas não são gravadas).
3. Suba `index.html` e `data.enc.json` para o repositório (pode ser pelo botão "Add file > Upload files" do GitHub).
4. Em Settings > Pages, publique a branch principal.
