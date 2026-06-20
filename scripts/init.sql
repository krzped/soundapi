-- charset ustawiony przez --character-set-server w docker-compose.yml
CREATE DATABASE IF NOT EXISTS db_soundapi
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
