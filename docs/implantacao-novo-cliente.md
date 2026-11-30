# Guia Técnico de Implantação para Novo Cliente

Este documento descreve o passo a passo para implantar a solução de **Atendimento e Triagem Comercial via n8n + WhatsApp** em uma nova empresa cliente em poucas horas, atendendo ao critério de padronização e replicabilidade do projeto **Vitrine 05 — Bugware Comercial**.

---

## 1. Pré-requisitos do Servidor / Máquina

- **Docker** e **Docker Compose** instalados.
- **Git** instalado para clonar o repositório.
- Um número de WhatsApp ativo para pareamento (ou conta na Meta Cloud API).
- Credenciais SMTP (para disparo de alertas de leads e falhas no `WF03`).

---

## 2. Configuração das Variáveis de Ambiente (`.env`)

1. Clone o repositório e crie o arquivo `.env` a partir do modelo:
   ```bash
   cp .env.example .env
   ```

2. Altere as variáveis abaixo no `.env` para os valores exclusivos do novo cliente (nunca utilize chaves padrão em produção):

| Variável | Descrição | O que alterar para o novo cliente |
| :--- | :--- | :--- |
| `N8N_ENCRYPTION_KEY` | Chave de criptografia das credenciais do n8n | Gerar uma string aleatória forte e única |
| `N8N_WEBHOOK_URL` | URL pública/local onde o n8n recebe webhooks | Em produção, usar o domínio HTTPS (ex: `https://n8n.cliente.com.br/`) |
| `N8N_EDITOR_BASE_URL` | URL base de acesso ao editor do n8n | Mesmo domínio de acesso ao painel |
| `POSTGRES_DB` | Nome do banco de dados | Ex: `cliente_leads_db` |
| `POSTGRES_USER` | Usuário do PostgreSQL | Usuário dedicado (ex: `cliente_admin`) |
| `POSTGRES_PASSWORD` | Senha do PostgreSQL | Senha forte exclusiva |
| `EVOLUTION_SERVER_URL` | URL de acesso da Evolution API | Em produção, usar domínio HTTPS (ex: `https://api.cliente.com.br`) |
| `EVOLUTION_API_KEY` | Token global de autenticação da Evolution API | Gerar uma nova chave API única para o cliente |

3. Suba a infraestrutura completa:
   ```bash
   docker compose up -d
   ```
   O banco PostgreSQL será inicializado automaticamente com as tabelas `public.conversas_sessao` e `public.leads` definidas em `database/init.sql`.

---

## 3. Configuração da Instância WhatsApp (Evolution API)

1. **Criar a instância do cliente** (`POST /instance/create` com header `apikey: <EVOLUTION_API_KEY>`):
   ```json
   {
     "instanceName": "nome_da_empresa_atendimento",
     "token": "token_exclusivo_da_instancia",
     "qrcode": true,
     "integration": "WHATSAPP-BAILEYS"
   }
   ```
2. **Conectar o WhatsApp**:
   - Acesse `/instance/connect/nome_da_empresa_atendimento` (ou utilize o `test-panel.html` em ambiente local) e leia o QR Code com o WhatsApp dedicado da empresa.
3. **Configurar o Webhook apontando para o n8n** (`POST /webhook/set/nome_da_empresa_atendimento`):
   ```json
   {
     "webhook": {
       "enabled": true,
       "url": "http://n8n:5678/webhook/evolution-messages",
       "byEvents": false,
       "base64": false,
       "events": ["MESSAGES_UPSERT"]
     }
   }
   ```

---

## 4. Importação e Parametrização no n8n

Acesse o painel do n8n (`http://localhost:5678` ou domínio configurado) e siga os passos:

### 4.1. Criar as Credenciais
1. **PostgreSQL (`Postgres Vitrine` / `Postgres account`)**:
   - **Host**: `postgres` *(nome do serviço na rede Docker; não usar `localhost`)*
   - **Database**: valor de `POSTGRES_DB` (padrão: `bugware_db`)
   - **User**: valor de `POSTGRES_USER`
   - **Password**: valor de `POSTGRES_PASSWORD`
   - **Port**: `5432`
   - **SSL**: `Disable` (em rede interna Docker)
2. **SMTP (`SMTP Account`)**:
   - Configurar servidor SMTP, porta, usuário e senha do e-mail comercial do cliente para os envios do `WF03`.

### 4.2. Importar e Customizar os 3 Workflows (`workflows/`)
Importe os arquivos JSON na seguinte ordem e ajuste apenas os pontos de parametrização:

1. **`WF03_Persistencia_Comercial.json`**:
   - Vincule a credencial do **PostgreSQL** no nó `Salvar Lead` e a credencial **SMTP** nos nós de e-mail.
   - No nó `Notificar Lead Qualificado` e `Notificar Falha de Gravação do Lead`, altere `fromEmail` e `toEmail` para os e-mails da equipe do cliente.
   - No nó `Elaborar Mensagem de Conclusão`, ajuste o nome da empresa no texto enviado ao lead.
   - **Ative (Publish)** o workflow.

2. **`WF02_Atendimento_Triagem.json`**:
   - Vincule a credencial do **PostgreSQL** nos nós `Postgres - Consultar Estado da Sessão` e `Postgres - Salvar Estado da Sessão`.
   - No nó `Code - Decidir Próximo Passo`, customize apenas as constantes de texto (`MENU`, `INTERESSES`, `LISTA_INTERESSES`, links de portfólio e respostas de FAQ) com a identidade do novo cliente.
   - Configure a chamada ao `WF03` para apontar para o webhook/workflow de persistência ativo.
   - **Ative (Publish)** o workflow.

3. **`WF01_Gateway_WhatsApp.json`**:
   - Vincule a credencial do **PostgreSQL** no nó `Postgres Vitrine` (responsável pela trava de *Handoff*).
   - No nó `Execute Workflow - Chamar Triagem`, o campo **Workflow ID** estará preenchido com o placeholder `SUB_WORKFLOW_TRIAGEM_ID`. Substitua pelo **ID real do `WF02_Atendimento_Triagem`** no seu n8n: abra o `WF02`, copie o código alfanumérico da URL do navegador (`http://localhost:5678/workflow/`**`ESTE_CODIGO`**) e cole no campo Workflow ID do nó.
   - No nó `HTTP - Enviar Mensagem Evolution`, atualize a URL com o novo `instanceName` (`http://evolution_api:8080/message/sendText/<instanceName>`) e o header `apikey` com a `EVOLUTION_API_KEY` do `.env`.
   - **Ative (Publish)** o workflow.

---

## 5. Ambiente de Demonstração vs. Recomendações para Produção

> [!IMPORTANT]
> **Transparência sobre a configuração atual de demonstração:**
> Durante os testes e validação deste projeto na Vitrine 05, a integração com a Evolution API foi executada utilizando o **WhatsApp pessoal** de integrantes da equipe. Por questões de **privacidade e proteção de dados pessoais (LGPD)**, diversas opções de armazenamento e sincronização da Evolution API foram **intencionalmente desativadas** no ambiente de desenvolvimento/demonstração.

### O que foi simplificado no ambiente de demonstração (sem afetar o MVP)
- **No `docker-compose.yml` (Evolution API)**:
  - `DATABASE_SAVE_DATA_CHATS=false`
  - `DATABASE_SAVE_DATA_CONTACTS=false`
  - `DATABASE_SAVE_DATA_MESSAGES=false`
  - `DATABASE_SAVE_MESSAGE_UPDATE=false`
  - `CACHE_LOCAL_ENABLED=true` e `CACHE_REDIS_ENABLED=false`
- **Nas configurações da instância (`test-panel.html`)**:
  - `syncFullHistory: false` (não baixa histórico de conversas antigas)
  - `readMessages: false` e `readStatus: false` (não marca mensagens pessoais como lidas automaticamente)
  - `groupsIgnore: true` (ignora qualquer mensagem de grupo)
  - Disponibilização de botão de desconexão e exclusão imediata da sessão após os testes.

Essas adaptações **não comprometem nenhum requisito obrigatório do MVP**: o recebimento em tempo real, o menu de triagem, a captura e validação dos dados do lead, o envio de resposta, a gravação estruturada no PostgreSQL (`leads` e `conversas_sessao`), o *Handoff* humano e o encaminhamento comercial funcionam integralmente.

### Recomendações obrigatórias para Ambiente de Produção
Ao implantar a solução definitivamente em uma empresa cliente, recomenda-se:

1. **Número Dedicado ou API Oficial**: Utilizar exclusivamente um número corporativo (WhatsApp Business) dedicado ao atendimento comercial — ou migrar o `WF01` para a **WhatsApp Cloud API oficial (Meta)** — evitando bloqueios e mistura com conversas pessoais.
2. **Persistência e Auditoria (Conforme LGPD)**: Habilitar `DATABASE_SAVE_DATA_MESSAGES=true`, `DATABASE_SAVE_DATA_CHATS=true` e `readMessages: true` caso a empresa deseje manter histórico completo de atendimentos e confirmação de leitura para o cliente.
3. **Cache com Redis**: Em cenários de alto volume de mensagens simultâneas, substituir `CACHE_LOCAL_ENABLED=true` por `CACHE_REDIS_ENABLED=true` com um serviço Redis dedicado.
4. **HTTPS e Proxy Reverso**: Expor o n8n e a Evolution API atrás de um proxy reverso (Nginx, Traefik ou Caddy) com certificados SSL/TLS válidos, nunca expondo portas sem criptografia na internet.
5. **Segurança e Backups**:
   - Alterar todas as senhas e chaves de API padrão do `.env.example`.
   - Configurar rotina de backup automático do volume `postgres_data` (onde ficam os leads qualificados).
   - Restringir o acesso ao editor do n8n e ao painel da Evolution API por firewall ou VPN.
