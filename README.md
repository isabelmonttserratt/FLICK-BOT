# FLICK Sales Bot

Bot de Discord que publica os painéis de vendas e suporte e gerencia tickets de compra e suporte com atendimento da equipe.

## 1. Criar o bot no Discord

1. Acesse https://discord.com/developers/applications e crie uma aplicação.
2. Em **Bot**, gere o token (**Reset Token**) e guarde-o.
3. Convide o bot para o servidor com as permissões:
   - Ver canais, Enviar mensagens, Ler histórico de mensagens, Anexar arquivos, Inserir links
   - Gerenciar canais (para criar, editar e excluir tickets nas categorias de vendas e suporte)
   - Gerenciar mensagens (para limpar e republicar os painéis no boot e fixar o ticket)
4. As intents privilegiadas são opcionais. Para o transcript incluir o texto das mensagens, ative **Message Content Intent** em **Bot** e defina `MESSAGE_CONTENT_INTENT=1`.

## 2. Subir para o GitHub

O `.gitignore` bloqueia `.env`, `.env.*` (exceto `.env.example`), caches do Python, ambientes virtuais e arquivos de editor. O `.env` é apenas para testes locais; no Railway as variáveis ficam na aba **Variables**.

```bash
cd flick-sales-bot
git init
git add .
git status --short
git commit -m "FLICK Sales Bot"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/flick-sales-bot.git
git push -u origin main
```

Antes do commit, confirme que `.env` não aparece em `git status --short` nem em `git ls-files`. Se o token já foi commitado alguma vez, rode `git rm --cached .env`, gere um novo token no Developer Portal e não reutilize o token exposto.

Para testar localmente, copie `.env.example` para `.env` e preencha os valores. O bot carrega o `.env` com `python-dotenv`, e o arquivo continua ignorado pelo Git.

## 3. Deploy no Railway

1. **New Project → Deploy from GitHub repo** e escolha o repositório. O Railway detecta Python pelo `requirements.txt` e usa o `.python-version` (3.12). O start é `python main.py`, definido pelo `Procfile` (`worker: python main.py`) e pela detecção automática do `main.py`.
2. Aba **Variables**, adicione:

| Variável | Valor |
|---|---|
| `DISCORD_TOKEN` | token do bot (obrigatório) |
| `PANEL_CHANNEL_ID` | ID do canal do painel (opcional) |
| `TICKET_CATEGORY_ID` | ID da categoria dos tickets (opcional) |
| `STAFF_ROLE_ID` | ID do cargo da equipe (opcional, `0` desativa) |
| `LOG_CHANNEL_ID` | ID do canal de logs (opcional, `0` desativa) |
| `MESSAGE_CONTENT_INTENT` | `1` para incluir o texto das mensagens no transcript (opcional) |

3. Não gere domínio público: é um worker e não expõe porta.
4. Nos logs, você deve ver `FLICK Sales Bot conectado` e as linhas `Painel de Vendas publicado` e `Painel de Suporte ... publicado` para cada painel configurado.

## 4. Uso

- **Painéis**: ao ligar, o bot apaga todas as mensagens e reenvia os painéis nos canais configurados: vendas (`PANEL_CHANNEL_ID`), suporte geral (`1585775179232182416`), suporte Exclusive (`1585779314530451586`) e suporte Essential (`1585779324269891594`).
- **Vendas**: o cliente escolhe o plano no menu e um ticket privado é aberto automaticamente, com um ticket de compra por cliente.
- **Suporte**: o botão **Abrir ticket** abre um ticket privado. O suporte geral abre na categoria `1586346392639635506` com nome `suporte-0001`; Exclusive e Essential abrem na categoria `1586345937679425547` com nomes `exclusive-0001` e `essential-0002` (numeração compartilhada na categoria). É permitido um ticket por cliente para cada suporte: geral, Exclusive e Essential.
- **Tickets**: qualquer pessoa com acesso ao ticket pode clicar em **Fechar ticket** e confirmar. O histórico é salvo em transcript no canal de logs (se configurado), o cliente recebe um aviso na DM e o canal é excluído.
- **Assumir**: membros da equipe clicam em **Assumir** para marcar o ticket como em atendimento.
- **/painel**: republica os painéis de vendas e suporte nos canais configurados (equipe).
- **/tickets**: lista os tickets abertos de vendas e suporte (equipe).
- A equipe é definida pelo cargo `STAFF_ROLE_ID`; administradores sempre têm acesso. Sem `STAFF_ROLE_ID`, vale a permissão **Gerenciar canais**.
- A numeração usa o maior número existente em cada categoria e sobe a cada ticket criado; reiniciar o bot com todos os tickets de uma categoria fechados reinicia a contagem daquela categoria.
