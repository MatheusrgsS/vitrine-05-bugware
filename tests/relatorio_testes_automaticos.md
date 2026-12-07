# Relatório dos testes automáticos

Executado em 06/12/2026 14:51 · 52 verificações · 51 OK · 0 falhas · 1 avisos

| Cenário | Verificação | Resultado | Detalhe |
|---|---|---|---|
| S7 | Opção 3 abre a lista de dúvidas | ✅ OK |  |
| S7 | FAQ 1 traz o texto oficial do site | ✅ OK |  |
| S7 | FAQ 2 traz o texto oficial do site | ✅ OK |  |
| S7 | FAQ 3 traz o texto oficial do site | ✅ OK |  |
| S7 | FAQ 4 traz o texto oficial do site | ✅ OK |  |
| S7 | FAQ 5 traz o texto oficial do site | ✅ OK |  |
| S7 | FAQ 6 traz o texto oficial do site | ✅ OK |  |
| S7 | FAQ 7 traz o texto oficial do site | ✅ OK |  |
| S7 | FAQ: número inválido repete a lista | ✅ OK |  |
| S7 | FAQ: cada resposta termina orientando escolher outro número ou MENU | ✅ OK |  |
| S7 | FAQ: MENU volta ao menu (INICIO, 5 opções) | ✅ OK |  |
| S12 | Lead válido → HTTP 200 | ✅ OK |  |
| S12 | Corpo traz ok:true e leadId numérico | ✅ OK |  |
| S12 | Lead foi gravado no banco | ✅ OK |  |
| S12 | Dados inválidos (nome vazio) → HTTP 400 | ✅ OK |  |
| S12 | Corpo traz ok:false | ✅ OK |  |
| S12 | Nenhum lead gravado para dados inválidos | ✅ OK |  |
| S14 | Serviço 1 (Sites e Landing Pages): pelo número | ✅ OK |  |
| S14 | Serviço 1: texto do serviço + "Recebemos seus dados" | ✅ OK |  |
| S14 | Serviço 1: envia o PDF certo | ✅ OK |  |
| S14 | Serviço 1: gravado com o nome oficial | ✅ OK |  |
| S14 | Serviço 2 (Sistemas Web Personalizados): pelo número | ✅ OK |  |
| S14 | Serviço 2: texto do serviço + "Recebemos seus dados" | ✅ OK |  |
| S14 | Serviço 2: envia o PDF certo | ✅ OK |  |
| S14 | Serviço 2: gravado com o nome oficial | ✅ OK |  |
| S14 | Serviço 3 (Aplicativos Móveis): digitado "aplicativos móveis" | ✅ OK |  |
| S14 | Serviço 3: texto do serviço + "Recebemos seus dados" | ✅ OK |  |
| S14 | Serviço 3: envia o PDF certo | ✅ OK |  |
| S14 | Serviço 3: gravado com o nome oficial | ✅ OK |  |
| S14 | Serviço 4 (Automação de Processos): pelo número | ✅ OK |  |
| S14 | Serviço 4: texto do serviço + "Recebemos seus dados" | ✅ OK |  |
| S14 | Serviço 4: envia o PDF certo | ✅ OK |  |
| S14 | Serviço 4: gravado com o nome oficial | ✅ OK |  |
| S14 | Serviço 5 (Automatização de Planilhas): digitado "planilhas" | ✅ OK |  |
| S14 | Serviço 5: texto do serviço + "Recebemos seus dados" | ✅ OK |  |
| S14 | Serviço 5: envia o PDF certo | ✅ OK |  |
| S14 | Serviço 5: gravado com o nome oficial | ✅ OK |  |
| S14 | Interesse fora da lista: pede um número de 1 a 6 | ✅ OK |  |
| S15 | MENU no meio do cadastro: INICIO e dados apagados | ✅ OK |  |
| S15 | "0" no meio do cadastro: INICIO e dados apagados | ✅ OK |  |
| S15 | MENU na lista de dúvidas: INICIO | ✅ OK |  |
| S15 | MENU no modo assistente: INICIO | ✅ OK |  |
| S15 | Modo assistente: "1" envia Quem somos | ✅ OK |  |
| S15 | Modo assistente: "3" abre as dúvidas frequentes | ✅ OK |  |
| S15 | IA responde sobre preço (não cai no texto fixo) | ✅ OK |  |
| S15 | IA não inventa valor (sem R$) | ✅ OK |  |
| S15 | IA não inventa prazo (sem "N dias/semanas/meses") | ✅ OK |  |
| S15 | IA não citou "aplicativo" na 2ª resposta (memória) | ⚠️ AVISO | Resposta simulada da IA sobre a bugWare.  Digite MENU para ver as opções ou 4 para falar com um especialista. |
| S15 | Cadastro concluído (FINALIZADO) | ✅ OK |  |
| S15 | Mensagem após o cadastro: IA responde (não cai no texto fixo) | ✅ OK |  |
| S15 | Após o cadastro: segue FINALIZADO e NENHUM segundo lead | ✅ OK |  |
| S15 | "0" depois de finalizar: INICIO e dados apagados | ✅ OK |  |
