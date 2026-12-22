"""Settings. Everything that differs between machines comes from environment variables (see .env.example)."""
import os

DB_HOST = os.environ.get('KYSY_DB_HOST', '127.0.0.1')
DB_PORT = int(os.environ.get('KYSY_DB_PORT', '1434'))
DB_NAME = 'DocVault'        # created by generate_db.py
READER = 'kysy_reader'      # read-only login the service uses; created by generate_db.py
LLM_URL = os.environ.get('KYSY_LLM_URL', 'http://127.0.0.1:8091').rstrip('/')   # llama.cpp server, OpenAI-style API
MODEL_NAME = os.environ.get('KYSY_MODEL_NAME', '')   # label on the Quality page; empty = ask the model server

def _need(name):
    v = os.environ.get(name)
    if not v: raise SystemExit('Set %s first (see .env.example).' % name)
    return v
def admin_password(): return _need('KYSY_SA_PASSWORD')          # only the database scripts use this
def reader_password(): return _need('KYSY_READER_PASSWORD')
