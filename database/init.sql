-- Esquema para a Evolution API
CREATE SCHEMA IF NOT EXISTS evolution;

-- Esquema do Core da Bugware
CREATE SCHEMA IF NOT EXISTS public;

-- Tabela 1: Sessões ativas do Chatbot (Controle de Estado - Requisito da Tarefa B2)
CREATE TABLE IF NOT EXISTS public.conversas_sessao (
    telefone VARCHAR(30) PRIMARY KEY,
    nome_contato VARCHAR(150),
    etapa_atual VARCHAR(50) DEFAULT 'INICIO', -- INICIO, DUVIDAS_FAQ, DUVIDAS_IA, AGUARDANDO_NOME, AGUARDANDO_EMPRESA, AGUARDANDO_INTERESSE, CONFIRMANDO_DADOS, CORRIGINDO_NOME, CORRIGINDO_EMPRESA, CORRIGINDO_INTERESSE, RETOMADA, FINALIZADO, TRANSBORDO_HUMANO, ENCERRADO
    dados_temporarios JSONB DEFAULT '{}'::jsonb,
    criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    atualizado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Tabela 2: Leads Qualificados (Persistência Comercial - Requisito da Tarefa C1)
CREATE TABLE IF NOT EXISTS public.leads (
    id SERIAL PRIMARY KEY,
    nome VARCHAR(150) NOT NULL,
    telefone VARCHAR(30) NOT NULL,
    empresa VARCHAR(150) NOT NULL,
    interesse VARCHAR(100) NOT NULL, -- Sites e Landing Pages, Sistemas Web Personalizados, Aplicativos Móveis, Automação de Processos, Automatização de Planilhas, Outros, Falar com especialista (pedido de contato pela opção 4 do menu)
    status_atendimento VARCHAR(50) DEFAULT 'QUALIFICADO', -- QUALIFICADO, EM_CONTATO, FECHADO, PERDIDO
    data_hora TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Comentários das tabelas para documentação
COMMENT ON TABLE public.conversas_sessao IS 'Controla a etapa em que o lead está na conversa com o n8n';
COMMENT ON TABLE public.leads IS 'Armazena os leads qualificados prontos para a equipe comercial';
