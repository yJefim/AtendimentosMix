# Painel de Atendimento (acesso restrito)

## Como funciona a segurança
Os dados ficam **criptografados** (AES-256) em `data.enc.json`. O site só consegue abri-los com um usuário e senha
autorizados. Mesmo que o repositório/site seja público, sem a senha o arquivo é ilegível.
- Use senhas longas (10+ caracteres, de preferência uma frase): quem baixar o arquivo pode tentar adivinhar a senha offline.
- Quem já abriu o painel pode ter copiado os dados. Para retirar um acesso, rode `build.py` de novo sem essa pessoa e publique o novo arquivo.
- **Nunca envie CSV nem `usuarios.json` ao GitHub** (o `.gitignore` já bloqueia). Só `index.html` e `data.enc.json` vão para o repositório.

## Atualizar os dados (todo mês) — direto do CSV do sistema, sem Power BI
1. Coloque o `Dados.csv` original do seu sistema (o mesmo que o Power BI importa) nesta pasta.
2. `pip install cryptography` (uma vez) e depois `python build.py`.
   O build calcula tudo sozinho: NPS, notas, sistemas, horários e os tempos TME/TMA/TMR **por dia**.
3. Suba `index.html` e `data.enc.json` para o repositório (Add file > Upload files do GitHub).
4. Atualize o site com Ctrl+F5.

### Usuários e senhas (sem digitar toda vez)
- Os acessos ficam em `usuarios.json` (só no seu PC, nunca suba ao GitHub). Cadastre uma vez; os próximos `python build.py` não pedem nada.
- `python build.py --add` cadastra um novo usuário ou troca a senha. `--listar` mostra quem tem acesso. `--remover nome` retira alguém.
- Senha mínima: 4 caracteres. **Atenção:** senhas curtas podem ser descobertas por quem baixar o `data.enc.json` e testar combinações no próprio computador. Para dados sensíveis, use 8+ caracteres.
- Sessão: o F5 não derruba o login; ele só encerra após 30 min sem atividade ou no botão Sair (vale por aba do navegador).

### Aba Tempos: dias e Drill Down
- Ao escolher datas em De/Até, a aba passa a mostrar a variação **dia a dia** (de um dia com atendimento para o seguinte) ou o **Resumo por mês** (ex.: 20–31/10 contra 01–11/11).
- Os valores diários são a média dos atendimentos finalizados vindos do `Dados.csv`. Conferido com o seu `Dados.csv` (nov/2026): bate com a tabela TMExTMAxTMR do Power BI com diferença de poucos segundos. Sem `tempos.csv`, as visões mensal e trimestral também são calculadas a partir do CSV.

### Alternativas (ainda funcionam)
`consulta_unica.dax`, `consulta.dax`, `consulta_tempos.dax` e `consulta_horarios.dax` (DAX Studio) continuam aceitas pelo `build.py`.

## Aba Consulta
O `build.py` também gera `consulta.enc.json` (atendimento a atendimento: nome, telefone, documento, técnico, nota, TME/TMA/TMR…), criptografado com a mesma chave. A cada build, suba **`data.enc.json` e `consulta.enc.json` juntos** (a chave muda a cada build). Contém dados pessoais de clientes: use senhas fortes e prefira repositório privado.
