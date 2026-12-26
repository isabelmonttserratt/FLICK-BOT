# FLICK Sales Bot

Bot de Discord que publica um painel de vendas e abre tickets de compra por botão.

## 1. Criar o bot no Discord

1. Acesse https://discord.com/developers/applications e crie uma aplicação.
2. Em **Bot**, gere o token (**Reset Token**) e guarde-o.
3. Convide o bot para o servidor com as permissões:
   - Ver canais, Enviar mensagens, Ler histórico de mensagens, Anexar arquivos
   - Gerenciar canais (para criar os tickets)
   - Gerenciar mensagens (para limpar o painel antigo)

Não são necessárias intents privilegiadas.

## 2. Subir para o GitHub

```bash
cd flick-sales-bot
git init
git add .
git commit -m "FLICK Sales Bot"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/flick-sales-bot.git
git push -u origin main
```

Confirme que o `.env` não aparece no repositório.

## 3. Deploy no Railway

1. **New Project → Deploy from GitHub repo** e escolha o repositório.
2. Aba **Variables**, adicione:

| Variável | Valor |
|---|---|
| `DISCORD_TOKEN` | token do bot (obrigatório) |
| `PANEL_CHANNEL_ID` | ID do canal do painel (opcional) |
| `TICKET_CATEGORY_ID` | ID da categoria dos tickets (opcional) |
| `STAFF_ROLE_ID` | ID do cargo da equipe (opcional, `0` desativa) |

3. Se o Railway não usar o Procfile, defina em **Settings → Deploy → Start Command**: `python main.py`
4. Não gere domínio público: é um worker.
5. Nos logs, você deve ver `FLICK Sales Bot conectado` e `Painel de vendas publicado com sucesso.`
