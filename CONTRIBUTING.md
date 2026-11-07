# Diretrizes de Desenvolvimento e Padronização — Bugware

Este documento define os padrões técnicos, estrutura de branches e convenções de nomenclatura para o desenvolvimento da **Vitrine 05 — Automação de Atendimento e Triagem Comercial via n8n**.

---

## 1. Divisão de Responsabilidades e Workflows

Para permitir que os 3 integrantes trabalhem simultaneamente sem conflitos no Git e no n8n, o sistema é dividido em **3 workflows modulares independentes**:

| Workflow | Arquivo em `workflows/` | Responsável | Finalidade Principal |
| :--- | :--- | :--- | :--- |
| **WF01 — Gateway WhatsApp** | `WF01_Gateway_WhatsApp.json` | Aluno 1 | Recebimento do Webhook (Evolution API), normalização de payload e envio de mensagens de volta. |
| **WF02 — Atendimento & Triagem** | `WF02_Atendimento_Triagem.json` | Aluno 2 | Controle de sessão do lead, menu inicial, coleta e validação de dados, portfólio e FAQ. |
| **WF03 — Persistência & Comercial** | `WF03_Persistencia_Comercial.json` | Aluno 3 | Gravação dos leads qualificados no banco de dados / Google Sheets e disparo de alertas comerciais. |

> [!IMPORTANT]
> **Nunca altere o arquivo `.json` de outro integrante diretamente.** A comunicação entre os fluxos é feita exclusivamente através do nó nativo **Execute Sub-workflow** (Execute Workflow) do n8n.

---

## 2. Contratos de Dados (Interfaces entre os Fluxos)

### 2.1. Do WF01 (Gateway) para o WF02 (Triagem)
O `WF01` normaliza a mensagem bruta recebida da Evolution API e repassa para o `WF02` com os seguintes campos padronizados:

```json
{
  "remoteJid": "5534999999999@s.whatsapp.net",
  "phone": "5534999999999",
  "contactName": "João da Silva",
  "messageText": "Olá, gostaria de saber mais",
  "messageType": "conversation",
  "timestamp": 1730950000,
  "isFromMe": false
}
```

### 2.2. Do WF02 (Triagem) para o WF01 (Gateway - Resposta ao Cliente)
Quando o `WF02` precisa enviar uma mensagem de volta pelo WhatsApp:

```json
{
  "action": "send_message",
  "recipient": "5534999999999@s.whatsapp.net",
  "text": "Olá João! Bem-vindo à Bugware. Escolha uma das opções abaixo:\n1 - Conhecer Serviços\n2 - Dúvidas Frequentes\n3 - Falar com Especialista",
  "mediaUrl": ""
}
```

### 2.3. Do WF02 (Triagem) para o WF03 (Persistência & Comercial)
Quando o lead conclui com sucesso todas as etapas da triagem:

```json
{
  "nome": "João da Silva",
  "telefone": "5534999999999",
  "empresa": "Tech Solutions",
  "interesse": "Sistema Web",
  "dataHora": "2026-11-07T10:30:00Z"
}
```

---

## 3. Padrão de Nomenclatura dos Nós (Nodes) no n8n

Para garantir clareza visual e conformidade com os critérios de avaliação:

- **Formato**: `[Tipo / Ação] - [Finalidade Específica]`
- **Exemplos válidos**:
  - `Webhook - Receber Mensagem Evolution`
  - `Code - Normalizar Dados do Contato`
  - `If - Mensagem é de Grupo ou Status`
  - `Execute Workflow - Chamar Triagem`
  - `Postgres - Consultar Estado da Sessão`
  - `HTTP - Enviar Mensagem de Texto`
  - `Sheets - Inserir Novo Lead`
- **Evitar a todo custo**: Nomes padrão como `Code`, `HTTP Request 1`, `Set 2`.

---

## 4. Padrão Visual (Sticky Notes)

Todo workflow deve conter notas adesivas (**Sticky Notes**) agrupando blocos de nós por cor:

- 🟦 **Azul Claro**: Entrada / Webhooks / Gatilhos.
- 🟨 **Amarelo**: Tratamento de Dados, Normalização e Regras de Negócio.
- 🟩 **Verde**: Persistência (Banco de Dados / Planilhas).
- 🟪 **Roxo**: Chamadas Externas (Envio WhatsApp, Notificação Discord/Slack).
- 🟥 **Vermelho**: Tratamento de Erros / Respostas para Mensagens Inválidas.

---

## 5. Fluxo de Trabalho com Git (Branches e Commits)

### 5.1. Nomes de Branches
Crie branches baseadas no ID da sua tarefa ou funcionalidade:
- `feature/A1-ambiente-docker`
- `feature/B1-menu-triagem`
- `feature/B2-captura-lead`
- `feature/C1-estrutura-banco`

### 5.2. Como Exportar e Commitar seus Workflows
1. Finalize e teste a lógica no seu n8n local.
2. No menu do workflow, clique em **Download** ou selecione todos os nós (`Ctrl + A`), copie (`Ctrl + C`) e salve no arquivo `.json` correspondente dentro da pasta `workflows/`.
3. Faça commit e push para sua branch:
   ```bash
   git add workflows/WF0X_Seu_Workflow.json
   git commit -m "feat(triagem): adiciona validacao do campo empresa (B2)"
   git push origin feature/nome-da-sua-branch
   ```
4. Abra um **Pull Request** para a branch `main`.

---

## 6. Boas Práticas de Segurança

- **NUNCA** commite credenciais, API Keys, senhas ou tokens no Git.
- Todos os segredos devem ficar no arquivo `.env` (que já está configurado no `.gitignore`).
