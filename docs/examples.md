# Examples

Every table below is generated from the bundled data at build time.

## One participant

```python
import cenit

cenit.show(
    cenit.get_by_code("1013"),
    title="CENIT 1013",
    width=140,
)
```

```python exec="on" html="true" id="example-participant"
import cenit

print(cenit.to_svg(cenit.get_by_code("1013"), title="CENIT 1013", width=140))
```

## Several participants

```python
import cenit

cenit.show(
    [cenit.get_by_code("1013"), cenit.get_by_code("1070")],
    columns=(cenit.Column.NAME, cenit.Column.CODE, cenit.Column.ENTITY_TYPE),
    title="Participantes",
    width=100,
)
```

```python exec="on" html="true" id="example-participants"
import cenit

print(
    cenit.to_svg(
        [cenit.get_by_code("1013"), cenit.get_by_code("1070")],
        columns=(cenit.Column.NAME, cenit.Column.CODE, cenit.Column.ENTITY_TYPE),
        title="Participantes",
        width=100,
    )
)
```

## Grouped account columns

```python
import cenit

cenit.show(
    cenit.get_by_code("1013"),
    columns=(
        cenit.Column.NAME,
        cenit.Column.AccountTypeAndLength.SAVINGS,
        cenit.Column.AccountTypeAndLength.CHECKING,
    ),
    title="Tipos de cuenta",
    width=140,
)
```

```python exec="on" html="true" id="example-grouped"
import cenit

print(
    cenit.to_svg(
        cenit.get_by_code("1013"),
        columns=(
            cenit.Column.NAME,
            cenit.Column.AccountTypeAndLength.SAVINGS,
            cenit.Column.AccountTypeAndLength.CHECKING,
        ),
        title="Tipos de cuenta",
        width=140,
    )
)
```

## Totals

```python
import cenit

cenit.show(
    cenit.totals(),
    title="Totales",
    width=140,
)
```

```python exec="on" html="true" id="example-totals"
import cenit

print(cenit.to_svg(cenit.totals(), title="Totales", width=140))
```
