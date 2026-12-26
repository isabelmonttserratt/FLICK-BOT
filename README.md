# FLICK Sales Bot

Bot de Discord que publica um painel de vendas e abre tickets de compra por botão.

## Estrutura

```
flick-sales-bot/
├── main.py
├── requirements.txt
├── Procfile
├── .env.example
├── .gitignore
└── README.md
```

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
git commit -m "Primeira versão do FLICK Sales Bot"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/flick-sales-bot.git
git push -u origin main
```

Confirme que o `.env` **não** aparece no repositório (ele está no `.gitignore`).

## 3. Deploy no Railway

1. No Railway, clique em **New Project → Deploy from GitHub repo** e escolha o repositório.
2. Aba **Variables**, adicione:

| Variável | Valor |
|---|---|
| `DISCORD_TOKEN` | token do bot |
| `PANEL_CHANNEL_ID` | ID do canal do painel (opcional, já tem padrão) |
| `TICKET_CATEGORY_ID` | ID da categoria dos tickets (opcional, já tem padrão) |
| `STAFF_ROLE_ID` | ID do cargo da equipe (opcional, `0` desativa) |

3. Aba **Settings → Deploy → Start Command** (se o Railway não usar o Procfile automaticamente):
   ```
   python main.py
   ```
4. Não é preciso gerar domínio público: é um worker.
5. Acompanhe os logs. Você deve ver `FLICK Sales Bot conectado` e `Painel de vendas publicado com sucesso.`

## Observações

- O painel é recriado a cada reinício do bot (o canal é limpo antes).
- Os botões continuam funcionando após reinícios graças ao `custom_id` fixo e ao `add_view` no `setup_hook`.
- Um comprador só pode ter um ticket aberto por vez.
- Para trocar textos, preços ou o visual do painel, edite `PRODUCTS`, `create_panel()` e as descrições dos embeds em `main.py`.
