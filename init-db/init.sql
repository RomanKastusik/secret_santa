-- Create databases if they don't exist
SELECT 'CREATE DATABASE db_user'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'db_user')\gexec

SELECT 'CREATE DATABASE db_wishlists'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'db_wishlists')\gexec

SELECT 'CREATE DATABASE db_events'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'db_events')\gexec
