# EstuLanches

Aplicação web em português para cadastrar itens do cardápio, registrar pedidos e acompanhar seu status. A interface e a API são servidas pelo FastAPI; os dados são armazenados no PostgreSQL.

## Arquitetura

- **Aplicação:** Python 3.12, FastAPI, SQLAlchemy e Pydantic.
- **Banco:** PostgreSQL 16, em serviço e volume Docker separados.
- **Interface:** HTML, CSS e JavaScript servidos pelo próprio backend.
- **Rede:** somente a aplicação publica a porta 8000; o PostgreSQL fica na rede interna do Compose.
- **Proteções do container:** processo sem root, filesystem somente leitura, `cap_drop: ALL` e senha fornecida pelo ambiente.

## Executar com Docker Compose

1. Instale Docker Engine/Desktop com Docker Compose v2.
2. Crie o arquivo `.env` a partir do exemplo e substitua a senha de exemplo por uma senha forte:

   ```powershell
   Copy-Item .env.example .env
   # Edite .env antes de iniciar os serviços.
   ```

   Gere uma senha forte com `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
3. Inicie os serviços e confira a saúde:

   ```powershell
   docker compose up --build -d
   docker compose ps
   docker compose logs --tail=100 app db
   ```

4. Acesse <http://127.0.0.1:8000>. A verificação da API está em `/api/health`.
5. Para encerrar sem apagar os dados: `docker compose down`. O banco persiste no volume `postgres_data`. **Não use `docker compose down -v`** se quiser manter os dados.

Por padrão, a porta da aplicação está vinculada a `127.0.0.1`. Para acesso em rede escolar, configure um proxy reverso com TLS e controle de acesso e altere `APP_BIND_ADDRESS` conforme a topologia aprovada. A aplicação não inclui autenticação, autorização, backup automatizado ou migrações de esquema; estes requisitos precisam ser atendidos antes de expô-la a uma rede não confiável ou declará-la pronta para produção.

O Compose exige `POSTGRES_PASSWORD`; não existe senha de produção embutida. Não compartilhe o `.env`.

## Executar no VS Code sem Docker

Para usar o Live Server na porta padrão `5500`, abra `index.html` na raiz e escolha **Open with Live Server**. Em outro terminal, inicie a API:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

O Live Server entrega a interface; a API continua sendo servida pelo backend na porta `8000`. Se a porta do Live Server for alterada, use a porta padrão `5500` ou acesse a aplicação pelo backend em <http://127.0.0.1:8000>.

## Testes locais

Os testes usam SQLite isolado e não requerem Docker:

```powershell
python -m pip install -r requirements-test.txt
python -m pytest -q
```

Eles cobrem cálculo monetário (unitário) e fluxo HTTP com persistência (integração). A validação local não substitui subir e auditar o PostgreSQL definido no Compose.

## Observação de implantação

A aplicação, os testes e os arquivos Docker estão preparados. A implantação via Compose, a inspeção de `docker compose ps` e a auditoria dos logs precisam ser executadas em um computador com Docker; Docker não está instalado neste ambiente.
