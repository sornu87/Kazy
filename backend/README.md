# Kazy API — Sprint 0
Scaffold Django + DRF; apenas endpoint de liveness, sem autenticação de utilizadores nem regras de negócio implementadas.

## Local com Python (SQLite para smoke test)
Em backend/:
```sh
python -m venv .venv
# activar: Windows PowerShell .venv\Scripts\Activate.ps1; Linux/macOS source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py check
python manage.py test tests
python manage.py runserver 127.0.0.1:8000
```
Abrir http://127.0.0.1:8000/api/v1/health. Esperado: {"status":"ok","service":"kazy-api"}.

## Docker (PostgreSQL)
Na raiz: `docker compose up --build`, verificar /api/v1/health e usar `docker compose down` para parar. Sem exposição externa da base de dados. O Compose migra apenas tabelas base Django; o modelo de domínio e migrations serão implementados no Sprint 1. Liveness não testa a BD. Não usar essas configurações em produção.

Dependências definidas por intervalos como proposta inicial; gerar lock exacto e rever segurança depois de instalar/testar. Nesta sessão, Docker e Django não estão disponíveis; smoke tests requerem execução em ambiente autorizado.
