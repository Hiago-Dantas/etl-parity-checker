# etl-parity-checker

[![tests](https://github.com/Hiago-Dantas/etl-parity-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/Hiago-Dantas/etl-parity-checker/actions)

🇧🇷 Português · [🇺🇸 English](README.en.md)

Ferramenta para **validar a migração de um ETL legado** (SSIS, procedures, planilhas…) comparando, linha a linha, a saída antiga (gabarito) com a saída nova, **antes do cutover**.

> Projeto de estudo baseado em uma prática que uso no trabalho: ao reescrever pacotes SSIS em Python, cada tabela só troca de origem depois que o comparador fecha 100% contra o legado.

## O que ela verifica

| Verificação | Por quê |
|---|---|
| Contagem de linhas | Primeiro sinal de filtro ou join errado |
| Chaves duplicadas (nos dois lados) | Join que multiplica linhas passa despercebido em soma |
| Chaves só de um lado | Registros perdidos ou sobrando |
| Valores diferentes por coluna | Arredondamento, conversão de tipo, regra de negócio |
| Totais numéricos por coluna | Visão rápida para o pessoal do negócio |
| Diferença de schema | Coluna renomeada/esquecida |

Normalização antes da comparação: nomes de coluna em minúsculo, `trim` em textos, `''` tratado como `NULL` (comum em ERPs), datas em ISO e números arredondados. Tolerância numérica configurável.

## Uso

```bash
pip install -e ".[mssql,postgres]"

parity \
  --left-url  "mssql+pyodbc://usuario:senha@servidor/dw?driver=ODBC+Driver+18+for+SQL+Server" \
  --left-query "SELECT * FROM dbo.fato_vendas_legado WHERE data >= '2026-01-01'" \
  --right-url "postgresql+psycopg://usuario:senha@localhost/dw" \
  --right-query queries/fato_vendas_novo.sql \
  --keys id_venda \
  --tolerance 0.01 \
  --ignore dt_carga \
  --report parity.md
```

O código de saída é `0` quando bate e `1` quando há divergência, então dá para colocar no CI ou num flow do Prefect/Airflow como *quality gate*.

Também funciona como biblioteca:

```python
from parity import compare, fetch
from parity.report import to_markdown

legado = fetch(url_legado, "SELECT * FROM fato_legado")
novo   = fetch(url_novo,   "SELECT * FROM fato_novo")
resultado = compare(legado, novo, keys=["id_venda"], tolerance=0.01)
print(to_markdown(resultado))
```

## Exemplo de relatório

```
# Parity report
**Status:** ❌ FAIL

| Check                      | Left (reference) | Right (candidate) |
|----------------------------|-----------------:|------------------:|
| Rows                       |          120,431 |           120,430 |
| Duplicated keys            |                0 |                 0 |
| Keys only on this side     |                1 |                 0 |
| Rows with different values |               12 |                   |
```

## Testes

```bash
pip install -e ".[dev]"
pytest
```

## Stack
Python · pandas · SQLAlchemy 2 · pytest · funciona com SQL Server, PostgreSQL, SQLite e qualquer banco suportado pelo SQLAlchemy.

## Licença
MIT
