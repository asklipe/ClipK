-- PostgreSQL LIMIT ALL means the result set is not limited.
SELECT id, name
FROM sample
ORDER BY id
LIMIT ALL;
