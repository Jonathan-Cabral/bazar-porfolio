import os
import random
import calendar
from datetime import datetime, date, timedelta
from decimal import Decimal
from flask import Flask, render_template, request, jsonify, redirect, url_for, abort
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, extract, text, UniqueConstraint
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# ---------- BRANDING / DEMO ----------
# Nome exibido na interface. Troque a env APP_NAME para renomear o produto.
APP_NAME = os.getenv("APP_NAME", "Vitrine")
APP_TAGLINE = os.getenv("APP_TAGLINE", "Gestão de Brechó & Consignação")
# Em modo demo, a UI mostra o banner/badge e o botão "Restaurar demo".
DEMO_MODE = os.getenv("DEMO_MODE", "1") not in ("0", "false", "False", "")
# Link para o repositório, exibido no banner da demo (opcional).
REPO_URL = os.getenv("REPO_URL", "")

# ---------- BANCO ----------
# Prioridade: DATABASE_URL > Cloud SQL (INSTANCE_CONNECTION_NAME) > Postgres
# explícito (DB_HOST) > SQLite local (padrão zero-config para a demo).
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    instance = os.getenv("INSTANCE_CONNECTION_NAME")
    db_host = os.getenv("DB_HOST")
    if instance or db_host:
        db_user = os.getenv("DB_USER", "postgres")
        db_pass = os.getenv("DB_PASS", "postgres")
        db_name = os.getenv("DB_NAME", "bazar_db")
        if instance:
            # Cloud SQL via Unix socket
            DATABASE_URL = (
                f"postgresql+psycopg2://{db_user}:{db_pass}@/{db_name}"
                f"?host=/cloudsql/{instance}"
            )
        else:
            db_port = os.getenv("DB_PORT", "5432")
            DATABASE_URL = f"postgresql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"
    else:
        # Padrão da demo: SQLite, sem nenhuma configuração de banco.
        sqlite_path = os.getenv("SQLITE_PATH", os.path.join(BASE_DIR, "bazar_demo.db"))
        DATABASE_URL = f"sqlite:///{sqlite_path}"

app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


@app.context_processor
def _inject_branding():
    """Disponibiliza nome/marca e flags da demo em todos os templates."""
    return {
        "APP_NAME": APP_NAME,
        "APP_TAGLINE": APP_TAGLINE,
        "DEMO_MODE": DEMO_MODE,
        "REPO_URL": REPO_URL,
    }


# ========== MODELS ==========

class Fornecedor(db.Model):
    __tablename__ = "fornecedores"
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(200), nullable=False)
    contato = db.Column(db.String(200))
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)
    pecas = db.relationship("Peca", backref="fornecedor", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "contato": self.contato,
        }


class Peca(db.Model):
    __tablename__ = "pecas"
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(100))
    descricao = db.Column(db.String(300), nullable=False)
    marca = db.Column(db.String(200))
    tamanho = db.Column(db.String(50))
    fornecedor_id = db.Column(db.Integer, db.ForeignKey("fornecedores.id"), nullable=False)
    valor_compra = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    valor_sugestao = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    valor_bazar = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    valor_venda = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    valor_repasse = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    quantidade = db.Column(db.Integer, nullable=False, default=1)
    vendida = db.Column(db.Boolean, default=False)
    data_compra = db.Column(db.Date, default=date.today)
    data_venda = db.Column(db.Date, nullable=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def lucro(self):
        if not self.vendida:
            return 0.0
        venda = float(self.valor_venda or 0) or float(self.valor_bazar or 0)
        return venda - float(self.valor_repasse or 0)

    def to_dict(self):
        return {
            "id": self.id,
            "codigo": self.codigo or "",
            "descricao": self.descricao,
            "marca": self.marca or "",
            "tamanho": self.tamanho or "",
            "fornecedor_id": self.fornecedor_id,
            "fornecedor_nome": self.fornecedor.nome if self.fornecedor else "",
            "valor_compra": float(self.valor_compra or 0),
            "valor_sugestao": float(self.valor_sugestao or 0),
            "valor_bazar": float(self.valor_bazar or 0),
            "valor_venda": float(self.valor_venda or 0),
            "valor_repasse": float(self.valor_repasse or 0),
            "lucro": self.lucro,
            "quantidade": self.quantidade,
            "vendida": self.vendida,
            "data_compra": self.data_compra.isoformat() if self.data_compra else None,
            "data_venda": self.data_venda.isoformat() if self.data_venda else None,
        }


class RegistroFornecedor(db.Model):
    __tablename__ = "registros_fornecedor"
    id = db.Column(db.Integer, primary_key=True)
    fornecedor_id = db.Column(db.Integer, db.ForeignKey("fornecedores.id"), nullable=False)
    descricao = db.Column(db.String(300), nullable=False)
    marca = db.Column(db.String(200))
    tamanho = db.Column(db.String(50))
    quantidade = db.Column(db.Integer, nullable=False, default=1)
    valor_fornecedor = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    valor_loja = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    data_entrada = db.Column(db.Date, default=date.today)
    status = db.Column(db.String(20), nullable=False, default="Pendente")
    peca_id = db.Column(db.Integer, db.ForeignKey("pecas.id"), nullable=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    fornecedor = db.relationship("Fornecedor", backref="registros")
    peca = db.relationship("Peca", foreign_keys=[peca_id])

    def to_dict(self):
        return {
            "id": self.id,
            "fornecedor_id": self.fornecedor_id,
            "descricao": self.descricao,
            "marca": self.marca or "",
            "tamanho": self.tamanho or "",
            "quantidade": self.quantidade,
            "valor_fornecedor": float(self.valor_fornecedor or 0),
            "valor_loja": float(self.valor_loja or 0),
            "data_entrada": self.data_entrada.isoformat() if self.data_entrada else None,
            "status": self.status,
            "peca_id": self.peca_id,
        }


class Custo(db.Model):
    __tablename__ = "custos"
    id = db.Column(db.Integer, primary_key=True)
    descricao = db.Column(db.String(200), nullable=False)
    categoria = db.Column(db.String(100), nullable=False, default="Geral")
    valor = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    tipo = db.Column(db.String(20), nullable=False, default="pontual")
    data = db.Column(db.Date, default=date.today)
    dia_vencimento = db.Column(db.Integer, nullable=True)
    responsavel = db.Column(db.String(120))
    observacao = db.Column(db.String(300))
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    pagamentos = db.relationship(
        "CustoPagamento",
        backref="custo",
        lazy=True,
        cascade="all, delete-orphan",
    )

    def pagamento_do_mes(self, ano, mes):
        for p in self.pagamentos:
            if p.referencia_ano == ano and p.referencia_mes == mes:
                return p
        return None

    def to_dict(self, ref_ano=None, ref_mes=None):
        if ref_ano is None or ref_mes is None:
            hoje = date.today()
            ref_ano, ref_mes = hoje.year, hoje.month

        if self.tipo == "recorrente":
            pago_atual = self.pagamento_do_mes(ref_ano, ref_mes) is not None
        else:
            data_ref = self.data or date.today()
            if data_ref.year == ref_ano and data_ref.month == ref_mes:
                pago_atual = self.pagamento_do_mes(ref_ano, ref_mes) is not None
            else:
                pago_atual = any(self.pagamentos)

        return {
            "id": self.id,
            "descricao": self.descricao,
            "categoria": self.categoria,
            "valor": float(self.valor or 0),
            "tipo": self.tipo,
            "data": self.data.isoformat() if self.data else None,
            "dia_vencimento": self.dia_vencimento,
            "responsavel": self.responsavel or "",
            "observacao": self.observacao or "",
            "pago": pago_atual,
            "ref_ano": ref_ano,
            "ref_mes": ref_mes,
        }


class CustoPagamento(db.Model):
    __tablename__ = "custos_pagamentos"
    id = db.Column(db.Integer, primary_key=True)
    custo_id = db.Column(db.Integer, db.ForeignKey("custos.id"), nullable=False)
    referencia_ano = db.Column(db.Integer, nullable=False)
    referencia_mes = db.Column(db.Integer, nullable=False)
    valor = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    pago_em = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("custo_id", "referencia_ano", "referencia_mes",
                         name="uq_custo_pagamento_periodo"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "custo_id": self.custo_id,
            "referencia_ano": self.referencia_ano,
            "referencia_mes": self.referencia_mes,
            "valor": float(self.valor or 0),
            "pago_em": self.pago_em.isoformat() if self.pago_em else None,
        }


# ========== ROUTES: PAGES ==========

@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/estoque")
def estoque():
    return render_template("estoque.html")


@app.route("/carrinho")
def carrinho_page():
    return render_template("carrinho.html")


@app.route("/fornecedores")
def fornecedores_page():
    return render_template("fornecedores.html")


@app.route("/fornecedores/<int:fid>")
def fornecedor_detalhe_page(fid):
    f = Fornecedor.query.get_or_404(fid)
    return render_template("fornecedor_detalhe.html", fornecedor=f)


@app.route("/custos")
def custos_page():
    return render_template("custos.html")


# ========== API: DASHBOARD ==========

@app.route("/api/dashboard")
def api_dashboard():
    total_pecas = db.session.query(func.coalesce(func.sum(Peca.quantidade), 0)).scalar()
    pecas_vendidas = db.session.query(func.coalesce(func.sum(Peca.quantidade), 0)).filter(Peca.vendida == True).scalar()
    pecas_estoque = total_pecas - pecas_vendidas

    venda_expr = func.coalesce(func.nullif(Peca.valor_venda, 0), Peca.valor_bazar)

    total_venda = float(db.session.query(
        func.coalesce(func.sum(venda_expr * Peca.quantidade), 0)
    ).filter(Peca.vendida == True).scalar())

    # Consignacao: o "custo" e o repasse ao fornecedor, realizado apenas apos a venda
    custo_vendas = float(db.session.query(
        func.coalesce(func.sum(Peca.valor_repasse * Peca.quantidade), 0)
    ).filter(Peca.vendida == True).scalar())

    # Potencial do estoque: quanto seria arrecadado e quanto seria pago se tudo vendesse
    valor_estoque = float(db.session.query(
        func.coalesce(func.sum(venda_expr * Peca.quantidade), 0)
    ).filter(Peca.vendida == False).scalar())

    custo_estoque = float(db.session.query(
        func.coalesce(func.sum(Peca.valor_repasse * Peca.quantidade), 0)
    ).filter(Peca.vendida == False).scalar())

    hoje = date.today()
    resumo = _resumo_custos(hoje.year, hoje.month)
    custos_fixos = resumo["fixos"]
    custos_variaveis = resumo["variaveis"]
    custos_total = resumo["total"]
    custos_pendentes = resumo["pendentes"]

    lucro_bruto = total_venda - custo_vendas
    lucro_liquido = lucro_bruto - custos_total
    margem = (lucro_liquido / total_venda * 100) if total_venda > 0 else 0
    ticket_medio = (total_venda / pecas_vendidas) if pecas_vendidas > 0 else 0

    # Vendas por mes (ultimos 6 meses)
    vendas_mes = db.session.query(
        extract("year", Peca.data_venda).label("ano"),
        extract("month", Peca.data_venda).label("mes"),
        func.sum(venda_expr * Peca.quantidade).label("total"),
        func.sum(Peca.quantidade).label("qtd"),
    ).filter(
        Peca.vendida == True,
        Peca.data_venda.isnot(None),
    ).group_by("ano", "mes").order_by("ano", "mes").limit(6).all()

    vendas_chart = [
        {"periodo": f"{int(v.mes):02d}/{int(v.ano)}", "total": float(v.total), "qtd": int(v.qtd)}
        for v in vendas_mes
    ]

    # Top fornecedores
    top_forn = db.session.query(
        Fornecedor.nome,
        func.sum(Peca.quantidade).label("qtd"),
        func.sum(venda_expr * Peca.quantidade).label("total"),
    ).join(Peca).filter(Peca.vendida == True).group_by(Fornecedor.nome).order_by(
        func.sum(venda_expr * Peca.quantidade).desc()
    ).limit(5).all()

    top_fornecedores = [
        {"nome": f.nome, "qtd": int(f.qtd), "total": float(f.total)}
        for f in top_forn
    ]

    return jsonify({
        "total_pecas": int(total_pecas),
        "pecas_vendidas": int(pecas_vendidas),
        "pecas_estoque": int(pecas_estoque),
        "total_venda": total_venda,
        "custo_vendas": custo_vendas,
        "valor_estoque": valor_estoque,
        "custo_estoque": custo_estoque,
        "custos_fixos": custos_fixos,
        "custos_variaveis": custos_variaveis,
        "custos_total": custos_total,
        "custos_pendentes": custos_pendentes,
        "lucro_bruto": lucro_bruto,
        "lucro_liquido": lucro_liquido,
        "margem": round(margem, 1),
        "ticket_medio": round(ticket_medio, 2),
        "vendas_chart": vendas_chart,
        "top_fornecedores": top_fornecedores,
        "categorias_custos": resumo["categorias"],
    })


# ========== API: PECAS ==========

@app.route("/api/pecas", methods=["GET"])
def listar_pecas():
    filtro = request.args.get("filtro", "todas")
    q = Peca.query.order_by(Peca.criado_em.desc())
    if filtro == "estoque":
        q = q.filter(Peca.vendida == False)
    elif filtro == "vendidas":
        q = q.filter(Peca.vendida == True)
    pecas = q.all()
    return jsonify([p.to_dict() for p in pecas])


@app.route("/api/pecas", methods=["POST"])
def criar_peca():
    data = request.json
    peca = Peca(
        descricao=data["descricao"],
        codigo=(data.get("codigo") or None),
        marca=data.get("marca", ""),
        tamanho=data.get("tamanho", ""),
        fornecedor_id=data["fornecedor_id"],
        valor_compra=data.get("valor_compra", 0),
        valor_sugestao=data.get("valor_sugestao", 0),
        valor_bazar=data.get("valor_bazar", 0),
        valor_venda=data.get("valor_venda", 0),
        valor_repasse=data.get("valor_repasse", 0),
        quantidade=data.get("quantidade", 1),
        data_compra=data.get("data_compra", date.today().isoformat()),
    )
    db.session.add(peca)
    db.session.commit()
    return jsonify(peca.to_dict()), 201


@app.route("/api/pecas/<int:peca_id>", methods=["PUT"])
def atualizar_peca(peca_id):
    peca = Peca.query.get_or_404(peca_id)
    data = request.json
    for campo in ["descricao", "codigo", "marca", "tamanho", "fornecedor_id", "valor_compra",
                  "valor_sugestao", "valor_bazar", "valor_venda", "valor_repasse",
                  "quantidade", "data_compra"]:
        if campo in data:
            valor = data[campo]
            if campo == "codigo":
                valor = (valor or "").strip() or None
            setattr(peca, campo, valor)
    db.session.commit()
    return jsonify(peca.to_dict())


@app.route("/api/pecas/<int:peca_id>/vender", methods=["POST"])
def vender_peca(peca_id):
    peca = Peca.query.get_or_404(peca_id)
    peca.vendida = True
    peca.data_venda = date.today()
    db.session.commit()
    return jsonify(peca.to_dict())


@app.route("/api/pecas/vender-lote", methods=["POST"])
def vender_lote():
    data = request.json or {}
    ids = data.get("ids") or []
    if not isinstance(ids, list) or not ids:
        return jsonify({"erro": "Nenhum item informado"}), 400

    pecas = Peca.query.filter(Peca.id.in_(ids)).all()
    hoje = date.today()
    vendidas = []
    for p in pecas:
        if p.vendida:
            continue
        p.vendida = True
        p.data_venda = hoje
        vendidas.append(p)
    db.session.commit()
    return jsonify({
        "vendidas": [p.to_dict() for p in vendidas],
        "total": len(vendidas),
    })


@app.route("/api/pecas/<int:peca_id>/devolver", methods=["POST"])
def devolver_peca(peca_id):
    peca = Peca.query.get_or_404(peca_id)
    peca.vendida = False
    peca.data_venda = None
    db.session.commit()
    return jsonify(peca.to_dict())


@app.route("/api/pecas/<int:peca_id>", methods=["DELETE"])
def deletar_peca(peca_id):
    peca = Peca.query.get_or_404(peca_id)
    db.session.delete(peca)
    db.session.commit()
    return jsonify({"ok": True})


# ========== API: FORNECEDORES ==========

@app.route("/api/fornecedores", methods=["GET"])
def listar_fornecedores():
    fornecedores = Fornecedor.query.order_by(Fornecedor.nome).all()
    return jsonify([f.to_dict() for f in fornecedores])


@app.route("/api/fornecedores", methods=["POST"])
def criar_fornecedor():
    data = request.json
    f = Fornecedor(nome=data["nome"], contato=data.get("contato", ""))
    db.session.add(f)
    db.session.commit()
    return jsonify(f.to_dict()), 201


@app.route("/api/fornecedores/<int:fid>", methods=["PUT"])
def atualizar_fornecedor(fid):
    f = Fornecedor.query.get_or_404(fid)
    data = request.json
    f.nome = data.get("nome", f.nome)
    f.contato = data.get("contato", f.contato)
    db.session.commit()
    return jsonify(f.to_dict())


@app.route("/api/fornecedores/<int:fid>", methods=["DELETE"])
def deletar_fornecedor(fid):
    f = Fornecedor.query.get_or_404(fid)
    db.session.delete(f)
    db.session.commit()
    return jsonify({"ok": True})


# ========== API: REGISTROS DO FORNECEDOR ==========

def _fechar_registro(registro):
    """Quando um registro tem status 'Fechado', cria a Peca no estoque."""
    if registro.peca_id:
        return Peca.query.get(registro.peca_id)

    valor_loja = float(registro.valor_loja or 0)
    valor_fornecedor = float(registro.valor_fornecedor or 0)
    valor_compra = valor_loja if valor_loja > 0 else valor_fornecedor
    valor_repasse = round(valor_compra * 0.5, 2)
    valor_venda = round(valor_compra * 1.3, 2)

    peca = Peca(
        descricao=registro.descricao,
        marca=registro.marca or "",
        tamanho=registro.tamanho or "",
        fornecedor_id=registro.fornecedor_id,
        valor_compra=valor_compra,
        valor_sugestao=valor_venda,
        valor_bazar=valor_venda,
        valor_venda=valor_venda,
        valor_repasse=valor_repasse,
        quantidade=registro.quantidade,
        data_compra=registro.data_entrada or date.today(),
    )
    db.session.add(peca)
    db.session.flush()
    registro.peca_id = peca.id
    return peca


@app.route("/api/fornecedores/<int:fid>/registros", methods=["GET"])
def listar_registros(fid):
    Fornecedor.query.get_or_404(fid)
    regs = RegistroFornecedor.query.filter_by(fornecedor_id=fid).order_by(
        RegistroFornecedor.criado_em.desc()
    ).all()
    return jsonify([r.to_dict() for r in regs])


@app.route("/api/fornecedores/<int:fid>/registros", methods=["POST"])
def criar_registro(fid):
    Fornecedor.query.get_or_404(fid)
    data = request.json or {}
    reg = RegistroFornecedor(
        fornecedor_id=fid,
        descricao=data.get("descricao", ""),
        marca=data.get("marca", ""),
        tamanho=data.get("tamanho", ""),
        quantidade=int(data.get("quantidade") or 1),
        valor_fornecedor=data.get("valor_fornecedor") or 0,
        valor_loja=data.get("valor_loja") or 0,
        data_entrada=data.get("data_entrada") or date.today().isoformat(),
        status=data.get("status") or "Pendente",
    )
    db.session.add(reg)
    db.session.flush()
    if reg.status == "Fechado":
        _fechar_registro(reg)
    db.session.commit()
    return jsonify(reg.to_dict()), 201


@app.route("/api/registros/<int:rid>", methods=["PUT"])
def atualizar_registro(rid):
    reg = RegistroFornecedor.query.get_or_404(rid)
    data = request.json or {}
    status_antigo = reg.status

    for campo in ["descricao", "marca", "tamanho", "quantidade",
                  "valor_fornecedor", "valor_loja", "data_entrada", "status"]:
        if campo in data:
            setattr(reg, campo, data[campo])

    if reg.status == "Fechado" and status_antigo != "Fechado":
        _fechar_registro(reg)
    elif reg.status != "Fechado" and reg.peca_id:
        peca = Peca.query.get(reg.peca_id)
        if peca:
            db.session.delete(peca)
        reg.peca_id = None

    db.session.commit()
    return jsonify(reg.to_dict())


@app.route("/api/registros/<int:rid>", methods=["DELETE"])
def deletar_registro(rid):
    reg = RegistroFornecedor.query.get_or_404(rid)
    if reg.peca_id:
        peca = Peca.query.get(reg.peca_id)
        if peca:
            db.session.delete(peca)
    db.session.delete(reg)
    db.session.commit()
    return jsonify({"ok": True})


# ========== API: CUSTOS ==========

def _ref_periodo():
    """Le ano/mes da query string ou retorna o atual."""
    hoje = date.today()
    try:
        ano = int(request.args.get("ano") or hoje.year)
        mes = int(request.args.get("mes") or hoje.month)
    except (TypeError, ValueError):
        ano, mes = hoje.year, hoje.month
    if mes < 1 or mes > 12:
        mes = hoje.month
    return ano, mes


def _custo_aplica_no_mes(custo, ano, mes):
    """Diz se um custo deve aparecer no mes/ano dado."""
    if custo.tipo == "recorrente":
        # comeca a partir da data de cadastro/inicio
        ini = custo.data or date.today()
        if (ano, mes) < (ini.year, ini.month):
            return False
        return True
    # pontual: aparece no proprio mes
    d = custo.data or date.today()
    return d.year == ano and d.month == mes


@app.route("/api/custos", methods=["GET"])
def listar_custos():
    ano, mes = _ref_periodo()
    custos = Custo.query.order_by(Custo.criado_em.desc()).all()
    visiveis = [c for c in custos if _custo_aplica_no_mes(c, ano, mes)]
    return jsonify({
        "ano": ano,
        "mes": mes,
        "custos": [c.to_dict(ano, mes) for c in visiveis],
    })


@app.route("/api/custos", methods=["POST"])
def criar_custo():
    data_in = request.json or {}
    descricao = (data_in.get("descricao") or "").strip()
    if not descricao:
        return jsonify({"erro": "descricao obrigatoria"}), 400

    tipo = data_in.get("tipo") or "pontual"
    if tipo not in ("pontual", "recorrente"):
        tipo = "pontual"

    data_str = data_in.get("data")
    try:
        data_val = datetime.strptime(data_str, "%Y-%m-%d").date() if data_str else date.today()
    except ValueError:
        data_val = date.today()

    dia_venc = data_in.get("dia_vencimento")
    if tipo == "recorrente":
        try:
            dia_venc = int(dia_venc) if dia_venc not in (None, "") else data_val.day
        except (TypeError, ValueError):
            dia_venc = data_val.day
        if dia_venc < 1: dia_venc = 1
        if dia_venc > 31: dia_venc = 31
    else:
        dia_venc = None

    custo = Custo(
        descricao=descricao,
        categoria=(data_in.get("categoria") or "Geral").strip() or "Geral",
        valor=data_in.get("valor") or 0,
        tipo=tipo,
        data=data_val,
        dia_vencimento=dia_venc,
        responsavel=(data_in.get("responsavel") or "").strip() or None,
        observacao=(data_in.get("observacao") or "").strip() or None,
    )
    db.session.add(custo)
    db.session.commit()
    return jsonify(custo.to_dict()), 201


@app.route("/api/custos/<int:cid>", methods=["PUT"])
def atualizar_custo(cid):
    custo = Custo.query.get_or_404(cid)
    data_in = request.json or {}

    if "descricao" in data_in:
        d = (data_in["descricao"] or "").strip()
        if not d:
            return jsonify({"erro": "descricao obrigatoria"}), 400
        custo.descricao = d
    if "categoria" in data_in:
        custo.categoria = (data_in["categoria"] or "Geral").strip() or "Geral"
    if "valor" in data_in:
        custo.valor = data_in["valor"] or 0
    if "tipo" in data_in and data_in["tipo"] in ("pontual", "recorrente"):
        custo.tipo = data_in["tipo"]
    if "data" in data_in and data_in["data"]:
        try:
            custo.data = datetime.strptime(data_in["data"], "%Y-%m-%d").date()
        except ValueError:
            pass
    if "dia_vencimento" in data_in:
        dv = data_in["dia_vencimento"]
        try:
            custo.dia_vencimento = int(dv) if dv not in (None, "") else None
        except (TypeError, ValueError):
            custo.dia_vencimento = None
    if "responsavel" in data_in:
        custo.responsavel = (data_in["responsavel"] or "").strip() or None
    if "observacao" in data_in:
        custo.observacao = (data_in["observacao"] or "").strip() or None

    if custo.tipo == "pontual":
        custo.dia_vencimento = None
    elif custo.dia_vencimento is None and custo.data:
        custo.dia_vencimento = custo.data.day

    db.session.commit()
    return jsonify(custo.to_dict())


@app.route("/api/custos/<int:cid>", methods=["DELETE"])
def deletar_custo(cid):
    custo = Custo.query.get_or_404(cid)
    db.session.delete(custo)
    db.session.commit()
    return jsonify({"ok": True})


@app.route("/api/custos/<int:cid>/pagar", methods=["POST"])
def pagar_custo(cid):
    custo = Custo.query.get_or_404(cid)
    data_in = request.json or {}
    hoje = date.today()
    try:
        ano = int(data_in.get("ano") or hoje.year)
        mes = int(data_in.get("mes") or hoje.month)
    except (TypeError, ValueError):
        ano, mes = hoje.year, hoje.month

    pagamento = custo.pagamento_do_mes(ano, mes)
    if pagamento:
        return jsonify(custo.to_dict(ano, mes))

    pagamento = CustoPagamento(
        custo_id=custo.id,
        referencia_ano=ano,
        referencia_mes=mes,
        valor=custo.valor,
    )
    db.session.add(pagamento)
    db.session.commit()
    return jsonify(custo.to_dict(ano, mes))


@app.route("/api/custos/<int:cid>/pagar", methods=["DELETE"])
def desfazer_pagamento(cid):
    custo = Custo.query.get_or_404(cid)
    hoje = date.today()
    try:
        ano = int(request.args.get("ano") or hoje.year)
        mes = int(request.args.get("mes") or hoje.month)
    except (TypeError, ValueError):
        ano, mes = hoje.year, hoje.month

    pagamento = custo.pagamento_do_mes(ano, mes)
    if pagamento:
        db.session.delete(pagamento)
        db.session.commit()
    return jsonify(custo.to_dict(ano, mes))


def _resumo_custos(ano, mes):
    """Calcula totais e categorias para o periodo."""
    custos = Custo.query.all()
    visiveis = [c for c in custos if _custo_aplica_no_mes(c, ano, mes)]

    fixos = sum(float(c.valor or 0) for c in visiveis if c.tipo == "recorrente")
    variaveis = sum(float(c.valor or 0) for c in visiveis if c.tipo == "pontual")
    total = fixos + variaveis

    pagos = 0.0
    pendentes = 0.0
    pendentes_recorrentes = 0
    for c in visiveis:
        d = c.to_dict(ano, mes)
        if d["pago"]:
            pagos += d["valor"]
        else:
            pendentes += d["valor"]
            if c.tipo == "recorrente":
                pendentes_recorrentes += 1

    por_categoria = {}
    por_responsavel = {}
    for c in visiveis:
        cat = c.categoria or "Geral"
        por_categoria[cat] = por_categoria.get(cat, 0.0) + float(c.valor or 0)
        resp = (c.responsavel or "").strip() or "Não definido"
        por_responsavel[resp] = por_responsavel.get(resp, 0.0) + float(c.valor or 0)
    categorias = sorted(
        [{"categoria": k, "total": v} for k, v in por_categoria.items()],
        key=lambda x: x["total"], reverse=True,
    )
    responsaveis = sorted(
        [{"responsavel": k, "total": v} for k, v in por_responsavel.items()],
        key=lambda x: x["total"], reverse=True,
    )

    return {
        "ano": ano,
        "mes": mes,
        "fixos": fixos,
        "variaveis": variaveis,
        "total": total,
        "pagos": pagos,
        "pendentes": pendentes,
        "pendentes_recorrentes": pendentes_recorrentes,
        "categorias": categorias,
        "responsaveis": responsaveis,
    }


@app.route("/api/custos/resumo", methods=["GET"])
def resumo_custos():
    ano, mes = _ref_periodo()
    return jsonify(_resumo_custos(ano, mes))


@app.route("/api/custos/calendario", methods=["GET"])
def calendario_custos():
    ano, mes = _ref_periodo()
    _, ultimo_dia = calendar.monthrange(ano, mes)
    dias = {d: [] for d in range(1, ultimo_dia + 1)}

    custos = Custo.query.all()
    for c in custos:
        if not _custo_aplica_no_mes(c, ano, mes):
            continue
        if c.tipo == "recorrente":
            dia = c.dia_vencimento or (c.data.day if c.data else 1)
            if dia > ultimo_dia:
                dia = ultimo_dia
        else:
            dia = c.data.day if c.data else 1
        if dia in dias:
            d = c.to_dict(ano, mes)
            d["dia"] = dia
            dias[dia].append(d)

    eventos = []
    for dia, items in dias.items():
        if items:
            eventos.append({
                "dia": dia,
                "total": sum(i["valor"] for i in items),
                "qtd": len(items),
                "itens": items,
            })

    return jsonify({
        "ano": ano,
        "mes": mes,
        "ultimo_dia": ultimo_dia,
        "primeiro_dia_semana": calendar.weekday(ano, mes, 1),
        "eventos": eventos,
    })


@app.route("/api/custos/historico", methods=["GET"])
def historico_custos():
    """Lista pagamentos agrupados por mes/ano, do mais recente para o mais antigo."""
    pagamentos = CustoPagamento.query.order_by(
        CustoPagamento.referencia_ano.desc(),
        CustoPagamento.referencia_mes.desc(),
        CustoPagamento.pago_em.desc(),
    ).all()

    grupos = {}
    for p in pagamentos:
        chave = (p.referencia_ano, p.referencia_mes)
        if chave not in grupos:
            grupos[chave] = {
                "ano": p.referencia_ano,
                "mes": p.referencia_mes,
                "total": 0.0,
                "itens": [],
            }
        custo = p.custo
        grupos[chave]["total"] += float(p.valor or 0)
        grupos[chave]["itens"].append({
            "pagamento_id": p.id,
            "custo_id": p.custo_id,
            "descricao": custo.descricao if custo else "(removido)",
            "categoria": custo.categoria if custo else "—",
            "tipo": custo.tipo if custo else "—",
            "valor": float(p.valor or 0),
            "pago_em": p.pago_em.isoformat() if p.pago_em else None,
        })

    return jsonify(sorted(grupos.values(),
                          key=lambda g: (g["ano"], g["mes"]),
                          reverse=True))


# ========== DEMO: SEED & RESET ==========

_FORNECEDORES_DEMO = [
    ("Ateliê da Lua", "(11) 99812-4471"),
    ("Brechó Camélia", "(21) 99654-2210"),
    ("Closet da Bia", "(31) 98741-9032"),
    ("Garimpo Vintage", "(41) 99988-1145"),
    ("Maison Reuse", "(48) 99123-7788"),
    ("Studio Reverso", "(11) 97412-6630"),
]

_MARCAS_DEMO = ["Zara", "Farm", "Renner", "C&A", "Levi's", "Animale",
                "Hering", "Shoulder", "Mango", "Forever 21", ""]
_TAMANHOS = ["PP", "P", "M", "G", "GG", "36", "38", "40", "42", "Único"]
_PECAS_DEMO = [
    "Blusa de seda floral", "Calça jeans skinny", "Vestido midi plissado",
    "Saia evasê de linho", "Camiseta básica algodão", "Jaqueta jeans oversized",
    "Short alfaiataria", "Blazer estruturado", "Macacão pantalona",
    "Cardigan de tricô", "Camisa social listrada", "Regata canelada",
    "Bermuda de moletom", "Cropped de alça", "Calça legging",
    "Vestido curto de festa", "Blusa ombro a ombro", "Top esportivo",
    "Saia longa estampada", "Casaco de lã", "Tênis branco", "Bolsa tiracolo",
    "Lenço de seda", "Kimono estampado", "Conjunto de moletom",
    "Vestido envelope", "Calça pantacourt", "Body de renda",
]

_CUSTOS_RECORRENTES = [
    ("Aluguel da loja", "Estrutura", 1200.00, 5, "Sócia A"),
    ("Energia elétrica", "Estrutura", 180.00, 12, "Sócia A"),
    ("Internet + telefone", "Estrutura", 120.00, 8, "Sócia B"),
    ("Sistema/assinaturas", "Operação", 89.90, 10, "Sócia B"),
    ("Pró-labore", "Pessoal", 800.00, 5, "Sócia A"),
]
_CUSTOS_PONTUAIS = [
    ("Tráfego pago Instagram", "Marketing", 320.00, "Sócia B"),
    ("Sacolas e embalagens", "Operação", 145.00, "Sócia A"),
    ("Manutenção araras/manequins", "Estrutura", 210.00, "Sócia A"),
    ("Sessão de fotos do catálogo", "Marketing", 450.00, "Sócia B"),
]


def _seed_demo():
    """Apaga os dados atuais e recria um conjunto fictício e coerente.

    Usado no boot (banco vazio) e pelo endpoint POST /api/demo/reset.
    """
    rng = random.Random(42)  # reprodutível: a demo fica sempre parecida

    # Limpa na ordem das dependências
    CustoPagamento.query.delete()
    Custo.query.delete()
    RegistroFornecedor.query.delete()
    Peca.query.delete()
    Fornecedor.query.delete()
    db.session.commit()

    fornecedores = []
    for nome, contato in _FORNECEDORES_DEMO:
        f = Fornecedor(nome=nome, contato=contato)
        db.session.add(f)
        fornecedores.append(f)
    db.session.commit()

    hoje = date.today()
    cod = 1000
    # Lista dobrada: ~56 peças (repetição é natural num brechó — variam código,
    # marca, tamanho e preço). Dá volume suficiente para KPIs realistas.
    for desc in _PECAS_DEMO + _PECAS_DEMO:
        cod += 1
        vc = round(rng.uniform(25, 140), 2)                # custo de aquisição
        vs = round(vc * rng.uniform(2.0, 3.0), 2)          # sugestão
        vb = round(vs * rng.uniform(0.88, 1.0), 2)         # preço de bazar
        vr = round(vb * rng.uniform(0.38, 0.48), 2)        # repasse ao fornecedor
        vendida = rng.random() < 0.58
        # Compra entre 1 e 6 meses atrás; venda depois, espalhada nos 6 meses
        dc = hoje - timedelta(days=rng.randint(20, 180))
        dv = None
        if vendida:
            dv = dc + timedelta(days=rng.randint(2, 45))
            if dv > hoje:
                dv = hoje
        p = Peca(
            codigo=f"AR{cod}",
            descricao=desc,
            marca=rng.choice(_MARCAS_DEMO),
            tamanho=rng.choice(_TAMANHOS),
            fornecedor_id=rng.choice(fornecedores).id,
            valor_compra=vc,
            valor_sugestao=vs,
            valor_bazar=vb,
            valor_venda=vb,
            valor_repasse=vr,
            quantidade=rng.choice([1, 1, 1, 2, 2, 3]),
            vendida=vendida,
            data_compra=dc,
            data_venda=dv,
        )
        db.session.add(p)
    db.session.commit()

    # Alguns registros de consignação (Pendente/Fechado)
    for f in fornecedores[:4]:
        for _ in range(rng.randint(1, 3)):
            vf = round(rng.uniform(20, 80), 2)
            reg = RegistroFornecedor(
                fornecedor_id=f.id,
                descricao=rng.choice(_PECAS_DEMO),
                marca=rng.choice(_MARCAS_DEMO),
                tamanho=rng.choice(_TAMANHOS),
                quantidade=rng.choice([1, 1, 2]),
                valor_fornecedor=vf,
                valor_loja=round(vf * 1.6, 2),
                data_entrada=hoje - timedelta(days=rng.randint(1, 60)),
                status=rng.choice(["Pendente", "Pendente", "Fechado"]),
            )
            db.session.add(reg)
            db.session.flush()
            if reg.status == "Fechado":
                _fechar_registro(reg)
    db.session.commit()

    # Custos recorrentes (fixos)
    recorrentes = []
    for desc, cat, valor, dia, resp in _CUSTOS_RECORRENTES:
        c = Custo(
            descricao=desc, categoria=cat, valor=valor, tipo="recorrente",
            data=hoje.replace(day=1) - timedelta(days=120),
            dia_vencimento=dia, responsavel=resp,
        )
        db.session.add(c)
        recorrentes.append(c)
    # Custos pontuais (variáveis), neste mês
    for desc, cat, valor, resp in _CUSTOS_PONTUAIS:
        c = Custo(
            descricao=desc, categoria=cat, valor=valor, tipo="pontual",
            data=hoje - timedelta(days=rng.randint(0, 20)), responsavel=resp,
        )
        db.session.add(c)
    db.session.commit()

    # Marca alguns recorrentes como pagos nos últimos 3 meses
    for c in recorrentes:
        ref = hoje
        for _ in range(3):
            if rng.random() < 0.7:
                db.session.add(CustoPagamento(
                    custo_id=c.id, referencia_ano=ref.year,
                    referencia_mes=ref.month, valor=c.valor,
                ))
            ref = (ref.replace(day=1) - timedelta(days=1))
    db.session.commit()


@app.route("/api/demo/reset", methods=["POST"])
def reset_demo():
    """Restaura os dados fictícios da demo (somente em DEMO_MODE)."""
    if not DEMO_MODE:
        return jsonify({"erro": "Reset disponível apenas no modo demo"}), 403
    _seed_demo()
    return jsonify({"ok": True, "mensagem": "Dados da demo restaurados."})


# ========== INIT ==========

def _migrar_schema():
    """Adiciona colunas novas em tabelas Postgres existentes (idempotente).

    Só roda no Postgres — no SQLite o create_all() já cria o schema atual,
    e a sintaxe `ADD COLUMN IF NOT EXISTS` não é suportada.
    """
    if db.engine.dialect.name != "postgresql":
        return
    stmts = [
        "ALTER TABLE pecas ADD COLUMN IF NOT EXISTS marca VARCHAR(200)",
        "ALTER TABLE pecas ADD COLUMN IF NOT EXISTS tamanho VARCHAR(50)",
        "ALTER TABLE pecas ADD COLUMN IF NOT EXISTS codigo VARCHAR(100)",
        "ALTER TABLE pecas ADD COLUMN IF NOT EXISTS valor_venda NUMERIC(10, 2) DEFAULT 0",
        "UPDATE pecas SET valor_venda = valor_bazar WHERE (valor_venda IS NULL OR valor_venda = 0) AND valor_bazar IS NOT NULL",
        "ALTER TABLE custos ADD COLUMN IF NOT EXISTS responsavel VARCHAR(120)",
    ]
    for sql in stmts:
        try:
            db.session.execute(text(sql))
        except Exception:
            db.session.rollback()
    db.session.commit()


with app.app_context():
    db.create_all()
    _migrar_schema()
    # Em modo demo, popula automaticamente se o banco estiver vazio.
    if DEMO_MODE and Fornecedor.query.count() == 0:
        _seed_demo()

if __name__ == "__main__":
    debug = os.getenv("FLASK_DEBUG", "1") == "1"
    port = int(os.getenv("PORT", "5000"))
    app.run(debug=debug, host="0.0.0.0", port=port)
