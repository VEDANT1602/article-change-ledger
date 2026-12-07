# Restarting the article ledger

The committed pages contain 5 distinct URL/text revisions. The overwrite-by-URL control kept 3. The transactional ledger kept 5 with 0 duplicates.

The interrupted page updates an existing article before adding another. Advancing the cursor early loses the second article. Committing both article writes and the cursor together lets the retry start with the entire page. See the rollback trace in [decisions.json](decisions.json).

This run exercises local SQLite transactions and authored HTML. A live crawler would also depend on the provider's cursor guarantees.
