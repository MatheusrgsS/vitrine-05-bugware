# Documentação da Arquitetura e Integração

Este documento detalha a arquitetura técnica da solução, a configuração do ambiente local, a conexão entre o n8n e a Evolution API, e os fluxos de dados entre os módulos.

---

## 1. Visão Geral da Arquitetura

```mermaid
flowchart LR
    User[WhatsApp Cliente] <-->|Mensagens| Evo[Evolution API v2]
    Evo <-->|Webhook HTTP / REST| N8N_Gateway[WF01 - Gateway WhatsApp]
    N8N_Gateway <-->|Execute Workflow| N8N_Triagem[WF02 - Triagem e Atendimento]
    N8N_Triagem -->|Execute Workflow| N8N_Comercial[WF03 - Persistência e Comercial]
    N8N_Triagem <-->|Estado da Sessão| PG[(PostgreSQL)]
    N8N_Comercial -->|Salvar Lead| PG
    N8N_Comercial -->|Notificação de Lead Quente| Email["E-mail SMTP"]
```

### Componentes:
1. **WhatsApp & Evolution API**: Conecta à rede do WhatsApp via QR Code e dispara eventos de Webhook para o n8n a cada mensagem recebida (`MESSAGES_UPSERT`).
2. **n8n (Gateway - WF01)**: Filtra mensagens enviadas pelo próprio bot (`fromMe == true`) e de grupos, extrai telefone e texto legível, e despacha para a triagem.
3. **n8n (Triagem - WF02)**: Verifica em que etapa o cliente está (tabela `conversas_sessao`), conduz o diálogo comercial, valida inputs e entrega o material de portfólio.
4. **n8n (Comercial - WF03)**: Grava os leads validados na tabela `leads` e dispara o aviso interno para o vendedor.
5. **PostgreSQL**: Banco compartilhado para persistência de dados e controle de estado das conversas.

---

## 2. Como Rodar o Ambiente Local

Para subir todo o ambiente de desenvolvimento (n8n, Evolution API e Postgres):

1. Clone o repositório:
   ```bash
   git clone <URL_DO_REPOSITORIO>
   cd vitrine-05-bugware
   ```
2. Crie o arquivo `.env` a partir do exemplo:
   ```bash
   cp .env.example .env
   ```
3. Suba os containers com Docker Compose:
   ```bash
   docker compose up -d
   ```
4. Acessos locais disponíveis:
   - **n8n**: `http://localhost:5678`
   - **Evolution API (Documentação/Painel)**: `http://localhost:8080/docs`
   - **PostgreSQL**: `localhost:5432` (Usuário: `postgres`, Senha: `<POSTGRES_PASSWORD do seu .env>`, Database: `bugware_db`)

---

## 3. Configurando a Conexão: Evolution API + n8n

### 3.1. Criar a Instância na Evolution API
Faça uma requisição `POST` para `http://localhost:8080/instance/create`:
- **Header**: `apikey: <APIKEY_DA_EVOLUTION (guardada na credencial do n8n e no .env)>`
- **Body JSON**:
```json
{
  "instanceName": "bugware_atendimento",
  "token": "bugware_token_123",
  "qrcode": true,
  "integration": "WHATSAPP-BAILEYS"
}
```

### 3.2. Conectar o WhatsApp
Acesse `http://localhost:8080/instance/connect/bugware_atendimento` e leia o QR Code gerado pelo app do WhatsApp.

### 3.3. Configurar o Webhook apontando para o n8n
Faça um `POST` para `http://localhost:8080/webhook/set/bugware_atendimento`:
- **Header**: `apikey: <APIKEY_DA_EVOLUTION (guardada na credencial do n8n e no .env)>`
- **Body JSON**:
```json
{
  "webhook": {
    "enabled": true,
    "url": "http://n8n:5678/webhook/evolution-messages",
    "byEvents": false,
    "base64": false,
    "events": [
      "MESSAGES_UPSERT"
    ]
  }
}
```

> [!NOTE]
> Como os containers estão na mesma rede Docker (`bugware_network`), a Evolution API alcança o n8n diretamente pelo nome de serviço `http://n8n:5678/webhook/evolution-messages` sem necessidade de túneis externos para testes locais entre containers.

---

## 4. Estrutura do Banco de Dados

O banco de dados já inicializa automaticamente as seguintes tabelas via `database/init.sql`:

### Tabela `conversas_sessao`
- `telefone` (VARCHAR, PK)
- `nome_contato` (VARCHAR)
- `etapa_atual` (VARCHAR): `INICIO`, `AGUARDANDO_NOME`, `AGUARDANDO_EMPRESA`, `AGUARDANDO_INTERESSE`, `FINALIZADO`
- `dados_temporarios` (JSONB): Guarda respostas parciais
- `atualizado_em` (TIMESTAMP)

### Tabela `leads`
- `id` (SERIAL, PK)
- `nome` (VARCHAR)
- `telefone` (VARCHAR)
- `empresa` (VARCHAR)
- `interesse` (VARCHAR)
- `status_atendimento` (VARCHAR)
- `data_hora` (TIMESTAMP)
