# Vitrine — Gestão de Brechó & Consignação

Sistema web de **controle financeiro e de estoque** para brechós e lojas de consignação.
Dashboard com indicadores, gestão de estoque, carrinho de vendas, cadastro de
fornecedores com fluxo de consignação e controle de custos fixos/variáveis com
calendário de vencimentos.

> 🧪 **Projeto de portfólio.** Esta é uma versão demonstrativa, com dados 100%
> fictícios e banco SQLite. Derivada de um sistema real que mantenho em produção
> (Cloud Run + Cloud SQL) para um cliente — aqui sem nenhuma informação do cliente.

**🔗 Demo ao vivo:** _(adicione a URL após o deploy)_

<!-- Dica: adicione um print da tela aqui -->
<!-- ![Dashboard](docs/screenshot-dashboard.png) -->

---

## ✨ Funcionalidades

- **Dashboard** — peças em estoque/vendidas, total vendido, lucro bruto e líquido,
  margem, ticket médio, gráfico de vendas por mês e ranking de fornecedores.
- **Estoque** — cadastro de peças (compra, sugestão, preço de bazar, repasse),
  filtros (todas / em estoque / vendidas), busca, vender, devolver, editar e excluir.
- **Carrinho** — seleção de peças (persistida em `localStorage`) e venda em lote.
- **Fornecedores** — cadastro e registros de consignação com status
  *Pendente/Fechado*; ao fechar, o registro vira automaticamente uma peça no estoque.
- **Custos** — custos pontuais e recorrentes, controle de pagamento por mês,
  calendário de vencimentos e histórico de pagamentos.

## 🛠️ Stack

| Camada | Tecnologia |
|---|---|
| Backend | Python · Flask 3 · SQLAlchemy |
| Banco | SQLite (demo) · PostgreSQL (produção) |
| Frontend | Jinja2 · CSS puro · JavaScript (sem framework) |
| Servidor | Gunicorn |
| Deploy | Render / Fly.io / Railway (demo) · Cloud Run + Cloud SQL (produção) |

A API é REST/JSON (`/api/...`) e o frontend é renderizado por Jinja2, consumindo a
API via `fetch`. Sem dependência de framework JS — vanilla por opção de simplicidade.

## 🚀 Rodando localmente

Pré-requisito: **Python 3.10+**. Não precisa de banco — usa SQLite por padrão.

```bash
# 1. (Recomendado) ambiente virtual
python -m venv .venv
# Windows:  .venv\Scripts\activate
# Linux/mac: source .venv/bin/activate

# 2. Dependências
pip install -r requirements.txt

# 3. Rodar
python app.py
```

Acesse **http://localhost:5000**. No primeiro boot, o banco é criado e populado com
dados fictícios automaticamente (modo demo). Para repovoar manualmente:

```bash
python seed.py
```

## ⚙️ Configuração

Tudo funciona sem nenhuma variável de ambiente. As opções (veja `.env.example`):

| Variável | Padrão | Uso |
|---|---|---|
| `APP_NAME` | `Vitrine` | Nome exibido na interface |
| `APP_TAGLINE` | `Gestão de Brechó & Consignação` | Subtítulo da marca |
| `DEMO_MODE` | `1` | Banner, badge DEMO, auto-seed e botão "Restaurar dados" |
| `REPO_URL` | — | Link "Ver código" no banner da demo |
| `DATABASE_URL` | — | URL completa do banco (ativa Postgres) |
| `SQLITE_PATH` | `./bazar_demo.db` | Caminho do arquivo SQLite |
| `PORT` | `5000` | Porta do servidor |

## ☁️ Deploy gratuito (Render)

O repositório já inclui `render.yaml`. No painel do Render:
**New → Blueprint** → aponte para o repositório → deploy.

No plano free o filesystem é efêmero: o SQLite é recriado a cada restart, o que
funciona como **reset automático** da demo. Também há um botão **"Restaurar dados"**
para repor os dados fictícios a qualquer momento.

> Funciona igualmente em Fly.io, Railway ou Cloud Run via o `Dockerfile` incluído.

## 📁 Estrutura

```
.
├── app.py             # Backend: models, API REST, seed e reset da demo
├── seed.py            # Popula dados fictícios (reusa _seed_demo do app)
├── requirements.txt
├── Dockerfile         # Imagem para deploy em qualquer host
├── render.yaml        # Blueprint de deploy no Render
├── templates/         # Páginas Jinja2 (dashboard, estoque, carrinho, custos...)
└── static/            # CSS, JS e logo (SVG)
```

## 📝 Notas

- **Sem autenticação:** por ser uma demo pública de escrita livre. Em produção, o
  acesso é restrito por rede/credenciais.
- **Dados fictícios e determinísticos:** o seed usa uma semente fixa, então a demo
  começa sempre com o mesmo conjunto coerente de dados.

---

_Versão de portfólio. O código de produção e os dados do cliente não estão aqui._
