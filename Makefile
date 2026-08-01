ifneq (,$(wildcard ./.env))
include .env
export 
ENV_FILE_PARAM = --env-file .env

endif

up_build:
	docker compose up --build 

up:
	docker compose up 

up_d:
	docker compose up -d

watch:
	docker compose watch 

down:
	docker compose down

down_f:
	docker compose down

show_logs:
	docker compose logs

serv:
	uvicorn src.main:app --reload

create_env:
	python3.12 -m venv venv

reqn:
	pip install -r requirements.txt

ureqn:
	pip freeze > requirements.txt

alembic_init:
	alembic init -t async migrations

mmig: 
	if [ -z "$(message)" ]; then \
		alembic revision --autogenerate; \
	else \
		alembic revision --autogenerate -m "$(message)"; \
	fi

mmig_auto:
	alembic revision --autogenerate
	
mig:
	alembic upgrade head

tests:
# 	pytest --disable-warnings -vv -x -s
	pytest tests/ -v -s

random_s:
	python3 -c "import secrets; print(secrets.token_urlsafe(32))"

redis:
	docker run --name redis -p 6379:6379 redis

redis_d:
	docker run -d --name redis -p 6379:6379 redis
