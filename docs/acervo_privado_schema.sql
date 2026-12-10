-- Synapsi: executar apenas em banco separado para o acervo, após conferir o projeto.
-- Proprietário/migrador não deve ser o papel de execução do motor.
BEGIN;
CREATE SCHEMA IF NOT EXISTS synapsi_kb;
REVOKE ALL ON SCHEMA synapsi_kb FROM PUBLIC;
CREATE TABLE IF NOT EXISTS synapsi_kb.fontes (
    id uuid PRIMARY KEY,
    titulo text NOT NULL CHECK (length(titulo) BETWEEN 1 AND 300),
    autores text NOT NULL DEFAULT '',
    edicao text NOT NULL DEFAULT '',
    categoria text NOT NULL CHECK (categoria IN ('norma','bibliografia','manual_referencia','metodologia','material_proprio')),
    url text NOT NULL DEFAULT '',
    direitos text NOT NULL CHECK (direitos IN ('metadados','proprio','dominio_publico','licenca_autorizada')),
    notas text NOT NULL DEFAULT '',
    estado text NOT NULL DEFAULT 'pendente' CHECK (estado IN ('pendente','revisado','arquivado')),
    criado_em timestamptz NOT NULL DEFAULT now(),
    revisado_em timestamptz,
    CHECK (estado <> 'revisado' OR revisado_em IS NOT NULL)
);
CREATE TABLE IF NOT EXISTS synapsi_kb.anexos (
    fonte_id uuid PRIMARY KEY REFERENCES synapsi_kb.fontes(id),
    nome text NOT NULL,
    tipo text NOT NULL,
    sha256 char(64) NOT NULL,
    conteudo bytea NOT NULL CHECK (octet_length(conteudo) BETWEEN 1 AND 5242880)
);
CREATE INDEX IF NOT EXISTS fontes_estado_idx ON synapsi_kb.fontes(estado);
CREATE TABLE IF NOT EXISTS synapsi_kb.eventos (
    id uuid PRIMARY KEY,
    fonte_id uuid NOT NULL REFERENCES synapsi_kb.fontes(id),
    acao text NOT NULL CHECK (acao IN ('cadastro','revisao','arquivamento')),
    quando timestamptz NOT NULL DEFAULT now()
);
-- O motor não recebe originais; consulta exclusivamente notas autorais e metadados revisados.
CREATE OR REPLACE VIEW synapsi_kb.referencias_revisadas AS
SELECT id,titulo,autores,edicao,categoria,url,notas,revisado_em
FROM synapsi_kb.fontes WHERE estado='revisado';
REVOKE ALL ON ALL TABLES IN SCHEMA synapsi_kb FROM PUBLIC;
COMMIT;
-- Conceder USAGE na schema e SELECT exclusivamente na view a uma role de leitura dedicada.
-- Conceder INSERT/SELECT/UPDATE estritamente necessários ao administrador de ingestão.
-- Criar roles e configurar senhas pelo console seguro, nunca no GitHub.
