# cenit

`cenit` provides versioned, offline lookups for the official CENIT compensation
code table.

```bash
uv add cenit
```

```python
import cenit

cenit.show(
    cenit.get_by_code("1013"),
    title="CENIT 1013",
    width=140,
)
```

```python exec="on" html="true" id="home-svg"
import cenit

print(cenit.to_svg(cenit.get_by_code("1013"), title="CENIT 1013", width=140))
```

See [Examples](examples.md) for more rendered tables.
