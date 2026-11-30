# cenit

Versioned, offline lookups for official CENIT compensation codes.

[Documentation](https://spapiernik.github.io/cenit/)

```bash
uv add cenit
```

```python
import cenit

participant = cenit.get_by_code("1013")
print(participant.name, participant.code)
print(participant.supports_account_number_length(cenit.AccountType.SAVINGS, 10))
print(participant.csv)
cenit.show(
    participant,
    columns=(cenit.Column.NAME, cenit.Column.CODE),
    width=120,
)
print(cenit.EntityType.BANK in participant.entity_types)
print(cenit.get_by_name("bamlom", default=None))
print(len(cenit.all_records()))
print(cenit.source().document_date)
```

`get_by_code` and `get_by_name` raise `ParticipantNotFound` unless `default` is given; `get_by_name` uses fuzzy matching. Rendering uses `cenit.show`, `cenit.to_text`, `cenit.to_html` and `cenit.to_svg`; importing `cenit.view` is not needed.

## API stability

The public API is not yet stable. Breaking changes may occur between minor releases while the project is under active development.

Pin your dependency version if you rely on specific behavior.
