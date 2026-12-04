#!/bin/sh
# Writes the corpus (documents, chunks with gemini-embedding-2 vectors) to dump/ for docker-compose.yml.
# Run from the repo root: sh sql/dump_corpus.sh   (DATABASE_URL from .env)
set -eu
DATABASE_URL="${DATABASE_URL:-$(grep '^DATABASE_URL=' .env | cut -d= -f2-)}"
mkdir -p dump
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 \
  -c "\copy documents (lex_id, title, form, status, searchable, entry_into_force, adopted_by, source_url, file) TO PROGRAM 'gzip > dump/documents.csv.gz' CSV" \
  -c "\copy chunks (id, lex_id, path, text, inferred, embedding_gemini2) TO PROGRAM 'gzip > dump/chunks.csv.gz' CSV"
ls -lh dump
