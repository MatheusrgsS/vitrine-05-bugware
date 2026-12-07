-- seed.sql: dados FICTÍCIOS para demonstração e teste (Projeto Vitrine 05)
-- NÃO rodar em produção; rodar apenas uma vez, após o init.sql
-- Carga:
--   docker cp database\seed.sql bugware_postgres:/tmp/seed.sql
--   docker exec bugware_postgres psql -U postgres -d bugware_db -f /tmp/seed.sql

INSERT INTO leads (nome, telefone, empresa, interesse, status_atendimento) VALUES
('Maria Silva', '5500000000001', 'Clínica Sorriso', 'Sites e Landing Pages', 'QUALIFICADO'),
('João Souza', '5500000000002', 'Souza Advocacia', 'Sistemas Web Personalizados', 'EM_CONTATO'),
('Ana Lima', '5500000000003', 'Lima Imóveis', 'Automação de Processos', 'QUALIFICADO'),
('Carlos Mendes', '5500000000004', 'Mendes E-commerce', 'Aplicativos Móveis', 'FECHADO'),
('Paula Rocha', '5500000000005', 'Rocha Odontologia', 'Automatização de Planilhas', 'PERDIDO'),
('Rafael Costa', '5500000000006', 'Costa Serviços', 'Outros', 'QUALIFICADO');

INSERT INTO conversas_sessao (telefone, nome_contato, etapa_atual, dados_temporarios) VALUES
('5500000000007', 'Bruno Alves', 'AGUARDANDO_EMPRESA', '{"nome": "Bruno Alves"}'),
('5500000000004', 'Carlos Mendes', 'FINALIZADO', '{}');