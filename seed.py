"""
Popula o banco com dados fictícios de demonstração.

Uso:
    python seed.py

Reaproveita a mesma rotina usada no boot da aplicação e no endpoint
POST /api/demo/reset, garantindo um único conjunto de dados de exemplo.
"""
from app import app, db, _seed_demo, Fornecedor

with app.app_context():
    db.create_all()
    _seed_demo()
    print(f"Seed concluído: {Fornecedor.query.count()} fornecedores e dados de exemplo criados.")
