import os

class CloudDB:
    def __init__(self):
        import psycopg
        from psycopg.rows import dict_row
        self.conn = psycopg.connect(os.environ['DATABASE_URL'], sslmode='require', connect_timeout=15, row_factory=dict_row)
        self.conn.execute('CREATE SCHEMA IF NOT EXISTS p2_agent')
        self.conn.execute('SET search_path TO p2_agent')
        self.conn.execute('CREATE TABLE IF NOT EXISTS tasks (chat BIGINT,msg BIGINT,status TEXT,answer TEXT,out_id BIGINT,attempts INTEGER DEFAULT 0,tid TEXT,PRIMARY KEY(chat,msg))')
        self.conn.execute('CREATE TABLE IF NOT EXISTS history(chat BIGINT,msg BIGINT,text TEXT,PRIMARY KEY(chat,msg))')
        self.conn.execute('CREATE TABLE IF NOT EXISTS games(title TEXT PRIMARY KEY)')
        self.conn.commit()
    def execute(self, sql, args=()):
        if sql.startswith('INSERT OR REPLACE INTO history'):
            sql='INSERT INTO history VALUES(?,?,?) ON CONFLICT(chat,msg) DO UPDATE SET text=EXCLUDED.text'
        elif sql.startswith('INSERT OR IGNORE INTO'):
            sql=sql.replace('INSERT OR IGNORE','INSERT',1)+' ON CONFLICT DO NOTHING'
        return self.conn.execute(sql.replace('?','%s'),args)
    def commit(self): self.conn.commit()
    def close(self): self.conn.close()
