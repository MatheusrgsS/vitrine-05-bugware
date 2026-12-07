# Casos de teste: melhorias e bônus

## Como testar

**1. Script automático (cobre a lógica):** `tests/testes_automaticos.py` simula clientes mandando mensagens ao WF01 e confere respostas, etapas, leads, PDFs, o resumo de IA do WF03 e o painel. Usa números falsos (DDD 00), então nada chega a pessoas reais, e apaga os dados de teste no fim.

```
# 1) n8n: Settings > n8n API > Create an API key
# 2) na pasta do projeto:
export N8N_API_KEY='cole-a-chave'
python3 tests/testes_automaticos.py            # tudo (uns 4 a 6 minutos)
python3 tests/testes_automaticos.py s4 s9      # só alguns cenários
python3 tests/testes_automaticos.py --limpar   # só apaga os dados de teste
```
Gera `relatorio_testes_automaticos.md` (serve como evidência nos relatórios). Os cenários são S1 a S15 (S14: os 5 serviços com texto e PDF; S15: MENU/0 em qualquer etapa, atalhos do assistente, mensagem após o cadastro, IA sem preço/prazo; S12: o WF03 responde 200/400 ao chamador; S13: com o WF03 fora do ar o cliente recebe aviso de problema, sem falsa confirmação, e tudo volta ao normal ao reativá-lo) e cobrem os casos M01 a M21, B01, B07, B08, B14, B15 e R01 a R03 abaixo, mais o `#assumir`/`#devolver` simulado.

**2. Testes manuais (dependem de celular, e-mail ou olho humano):** são os da seção D, uns 25 minutos.

Pré-requisitos: WF01 a WF06 importados e publicados; credenciais vinculadas; WhatsApp conectado; um segundo número para conversar com o bot (mensagens do próprio número do bot são ignoradas).

Convenção: **Envia** = mensagem do cliente; **Esperado** = o que o bot deve fazer.

## A. Melhorias no fluxo

| ID | Envia | Esperado |
|---|---|---|
| M01 | `menu` | Menu com 5 opções (1 Quem somos, 2 serviços, 3 dúvidas, 4 especialista, 5 Sair) |
| M02 | `1` | Texto de Quem somos + PDF. A lista de "outras opções" **não** traz a opção 1 (começa em 2) |
| M03 | `5` | Despedida; bot encerra. Nova mensagem qualquer (ex.: "quero um site") **não** recebe resposta |
| M04 | (após M03) `oi` | Saudação com o nome + menu (bot reativado) |
| M05 | `sair` no meio do cadastro | Despedida; dados temporários descartados |
| M06 | `quem somos` / `Quero saber sobre a bugWare` | Mesmo resultado de M02 |
| M07 | `quero conhecer os serviços` | Começa o cadastro (pede o nome) |
| M08 | `aplicativos móveis` | Começa o cadastro; depois da empresa, **pula** a pergunta de interesse e vai direto à confirmação com "Aplicativos Móveis" |
| M09 | `quero falar com um atendente` | Encaminha ao especialista; e-mail ao Comercial; lead "Falar com especialista" |
| M10 | `quais serviços vocês oferecem?` | Resposta da IA + menu (tem "?", vai para a IA) |
| M11 | `9` no menu | "Não entendi" + menu (sem IA) |
| M12 | Nome → empresa: ler a pergunta | A pergunta traz as dicas "Pessoa física / Não tenho" e "Prefiro não declarar" |
| M13 | Empresa: `Não tenho` | Gravada como **Pessoa física** |
| M14 | Empresa: `Prefiro não declarar` | Gravada como **Não declarada** |
| M15 | Cadastro completo até o interesse | **Tela de confirmação** com nome, empresa e interesse; lead **ainda não** gravado |
| M16 | Confirmação: `2`, novo nome | Volta à confirmação com o nome novo |
| M17 | Confirmação: `3`, nova empresa | Idem para empresa |
| M18 | Confirmação: `4`, novo serviço | Idem para interesse |
| M19 | Em qualquer correção: `voltar` | Volta à confirmação sem alterar |
| M20 | Confirmação: `1` (ou `sim`) | "Recebemos seus dados" + texto do serviço + PDF; lead gravado **uma vez** com os dados corrigidos |
| M21 | Confirmação: `6` ou `talvez` | "Não entendi" + a confirmação de novo |

## B. Bônus

| ID | Cenário | Esperado |
|---|---|---|
| B01 | Cliente envia `4` | Bot para de responder nessa conversa (só `menu`, `0` ou `sair` voltam) |
| B02 | Vendedor digita `#assumir` no chat do cliente (pelo celular do número do bot) | Bot fica em silêncio, mesmo para texto, áudio ou imagem do cliente |
| B03 | Vendedor digita `#devolver` | Próxima mensagem do cliente recebe a resposta do bot (volta ao menu) |
| B04 | Cliente envia imagem durante o atendimento humano | Bot **não** responde |
| B05 | Cliente envia áudio ("queria fazer um site") | Bot responde como se fosse texto |
| B06 | Gemini indisponível + áudio | "Não consegui entender esta mensagem" |
| B07 | Cliente conversa com a IA (opção 3 → 8), depois faz o cadastro e confirma | E-mail ao Comercial traz "Resumo da IA" de 3 linhas citando o que o cliente perguntou |
| B08 | Cadastro sem usar a IA | E-mail traz resumo de 3 linhas com base nos dados |
| B09 | Credencial do Gemini removida do WF03 | E-mail chega normalmente, sem a seção de resumo |
| B10 | Cliente para na pergunta da empresa; `UPDATE conversas_sessao SET atualizado_em = NOW() - INTERVAL '25 hours' WHERE telefone = 'NUMERO';` e executar o WF05 manualmente | Mensagem de retomada chega; conversa passa a RETOMADA |
| B11 | Responder `sim` | Bot repete a pergunta da empresa e o cadastro segue |
| B12 | Executar o WF05 de novo logo depois | Nenhuma mensagem nova (envio **único** por cliente) |
| B13 | Responder `menu` / `não` ao follow-up | Recomeça / encerra |
| B14 | Abrir `http://localhost:5678/webhook/dashboard` | Painel com conversas e leads do mês, taxa de conversão, pedidos de especialista, situação das conversas, leads por serviço e por mês, últimos 10 leads (telefone mascarado) |
| B15 | Confirmar um lead novo e recarregar o painel | "Leads captados" e a tabela refletem o novo lead |

## C. Regressão

| ID | Cenário | Esperado |
|---|---|---|
| R01 | `3`, depois `1` a `7` | Respostas do FAQ exatamente como no site |
| R02 | `3`, depois `8`, pergunta livre | IA responde + rodapé do menu |
| R03 | Falha do WF04 (sem credencial) | Texto fixo (fallback) no lugar da resposta da IA |
| R04 | Mensagem de grupo, reação, mensagem do próprio bot | Ignoradas |

## D. Só você consegue testar (celular real, e-mail, visual)

Use o WhatsApp de um segundo aparelho como cliente.

| ID | O que fazer | Esperado |
|---|---|---|
| D1 | Opção `1` e depois um cadastro completo até a confirmação | Os PDFs **chegam** no WhatsApp, abrem e têm o conteúdo certo (Quem somos e o do serviço) |
| D2 | No celular do número do bot, abra o chat do cliente e digite `#assumir`; do aparelho cliente mande "oi" | Bot em silêncio. Depois `#devolver` e "menu": o bot volta |
| D3 | Cliente grava um **áudio**: "queria fazer um site" | Bot responde como se fosse texto |
| D4 | Cliente envia uma **imagem** (com o bot ativo) e depois (com `#assumir` ativo) | Ativo: "não consegui entender esta mensagem". Pausado: nenhuma resposta |
| D5 | Follow-up com o **seu número**: pare no meio do cadastro, rode `UPDATE conversas_sessao SET atualizado_em = NOW() - INTERVAL '25 hours' WHERE telefone = 'SEU_NUMERO';` e execute o WF05 pelo botão "Execução manual" | Mensagem de retomada chega; `sim` volta à pergunta; rodar o WF05 de novo não reenvia |
| D6 | Caixa de entrada do Comercial | Chegaram: e-mail de "Cliente quer falar com especialista" e o de novo lead com **Resumo da IA** (3 linhas, legível) |
| D7 | WF06 > "Execução manual (testar o e-mail)" | Chega um e-mail curto explicando o anexo, com o PDF "Relatorio-bugWare-AAAA-MM.pdf" em roxo/lilás, legível e com telefones parcialmente ocultos |
| D10 | Abrir `http://localhost:5678/webhook/dashboard` | Painel em tons de roxo/lilás (sem verde) |
| D11 | Falha de gravação (HTTP 500 do WF03) | Não dá para forçar por payload; o caminho 500 é conferido só por inspeção do nó. Opcional: renomear temporariamente a tabela `leads`, confirmar um cadastro e ver o aviso "Tive um problema", depois desfazer |
| D8 | Abrir `http://localhost:5678/webhook/dashboard` no navegador | Painel bonito e com números coerentes |
| D9 | `sair` e depois "oi" pelo WhatsApp real | Despedida; bot em silêncio; "oi" reativa |

Se o D2 não pausar o bot, a Evolution não está entregando ao webhook as mensagens enviadas pelo próprio número; confira o evento `MESSAGES_UPSERT` da instância.

---
