# FLICK Sales Bot

Bot de Discord que publica um painel minimalista de vendas e gerencia tickets de compra com atendimento da equipe.

## 1. Criar o bot no Discord

1. Acesse https://discord.com/developers/applications e crie uma aplicação.
2. Em **Bot**, gere o token (**Reset Token**) e guarde-o.
3. Convide o bot para o servidor com as permissões:
   - Ver canais, Enviar mensagens, Ler histórico de mensagens, Anexar arquivos, Inserir links
   - Gerenciar canais (para criar, editar e excluir os tickets)
   - Gerenciar mensagens (para limpar o painel antigo e fixar o ticket)
4. As intents privilegiadas são opcionais. Para o transcript incluir o texto das mensagens, ative **Message Content Intent** em **Bot** e defina `MESSAGE_CONTENT_INTENT=1`.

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
| `LOG_CHANNEL_ID` | ID do canal de logs (opcional, `0` desativa) |
| `MESSAGE_CONTENT_INTENT` | `1` para incluir o texto das mensagens no transcript (opcional) |

3. Se o Railway não usar o Procfile, defina em **Settings → Deploy → Start Command**: `python main.py`
4. Não gere domínio público: é um worker.
5. Nos logs, você deve ver `FLICK Sales Bot conectado` e `Painel de vendas publicado`.

## 4. Uso

- **Painel**: o cliente escolhe o plano no menu e um ticket privado é aberto automaticamente, com um ticket por cliente.
- **Tickets**: qualquer pessoa com acesso ao ticket pode clicar em **Fechar ticket** e confirmar. O histórico é salvo em transcript no canal de logs (se configurado), o cliente recebe um aviso na DM e o canal é excluído.
- **Assumir**: membros da equipe clicam em **Assumir** para marcar o ticket como em atendimento.
- **/painel**: republica o painel no canal configurado (equipe).
- **/tickets**: lista os tickets abertos (equipe).
- A equipe é definida pelo cargo `STAFF_ROLE_ID`; administradores sempre têm acesso. Sem `STAFF_ROLE_ID`, vale a permissão **Gerenciar canais**.
- A numeração dos pedidos usa o maior número existente na categoria e sobe a cada ticket criado; reiniciar o bot com todos os tickets fechados reinicia a contagem.
