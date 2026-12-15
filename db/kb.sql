-- Public product evidence only. Independent of SIMULATED customer and audit data.
CREATE TABLE IF NOT EXISTS kb_chunk (
 passage_id text PRIMARY KEY, document text NOT NULL, section_path text[] NOT NULL,
 product_family text NOT NULL, effective_date date, kb_hash text NOT NULL,
 position integer NOT NULL, content text NOT NULL, embedding vector(512) NOT NULL,
 words tsvector GENERATED ALWAYS AS (to_tsvector('english',content)) STORED
);
CREATE INDEX IF NOT EXISTS kb_words ON kb_chunk USING gin(words);
CREATE INDEX IF NOT EXISTS kb_semantic ON kb_chunk USING hnsw(embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS kb_parent ON kb_chunk(document,section_path,position);
