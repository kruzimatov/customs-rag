#!/bin/sh
# Postgres init step (runs once on an empty volume, after 01-schema.sql): loads dump/ if it is there.
set -eu
if [ ! -f /dump/chunks.csv.gz ]; then
  echo "no /dump/chunks.csv.gz: database starts empty (see sql/dump_corpus.sh)"
  exit 0
fi
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c "\copy documents (lex_id, title, form, status, searchable, entry_into_force, adopted_by, source_url, file) FROM PROGRAM 'gunzip -c /dump/documents.csv.gz' CSV" \
  -c "\copy chunks (id, lex_id, path, text, inferred, embedding_gemini2) FROM PROGRAM 'gunzip -c /dump/chunks.csv.gz' CSV"
