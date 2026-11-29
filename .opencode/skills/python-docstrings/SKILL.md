---
name: python-docstrings
description: "Use when writing, reviewing or linting Python docstrings — PEP 257 conventions, Google, NumPy and Sphinx (reST) styles, Args/Returns/Raises/Yields/Examples sections, docstrings alongside type hints, doctest examples run by pytest, generating API docs with mkdocstrings or Sphinx autodoc and napoleon, and enforcing them with ruff pydocstyle (D) and pydoclint (DOC) rules."
license: MIT
---

# Python Docstrings

Make the agent write Python docstrings that state the contract (what, inputs, outputs, errors),
stay in sync with the signature, render cleanly in generated docs, and are enforced by the
linter and the test suite instead of by memory.

## When to Use This Skill
- Documenting a library, SDK or internal package's public API
- Choosing a docstring style for a project and configuring tools to match
- Turning on ruff docstring rules in an existing codebase without drowning in errors
- Generating an API reference with mkdocstrings (MkDocs) or Sphinx autodoc
- Adding runnable examples that double as tests

Docs site structure and hosting: `docs-site`. Project READMEs: `readme-writing`. Type hints
themselves: `python-type-checking`. HTTP API references: `api-docs`.

## Workflow
1. Pick **one** style per project — Google is the easiest to read and write; NumPy suits
   scientific code with long parameter tables; Sphinx/reST fields only for legacy Sphinx projects.
2. Configure ruff with that convention (below) so rules match the style.
3. Document every public module, class, function and method; private helpers only when the
   "why" is not obvious.
4. Let type hints carry types; the docstring explains meaning, units, valid ranges, defaults and
   side effects.
5. Add an `Examples:` section with doctests for anything with non-obvious input/output.
6. Build the docs in strict mode in CI so stale parameter names fail the build.

## PEP 257 Essentials
- Triple double quotes, even for one line: `"""Return the cart total in cents."""`
- First line: a one-sentence summary ending with a period, fitting on one line. Google style
  allows "Returns ..."; NumPy/PEP 257 prefer the imperative ("Return ...") — ruff D401 enforces it
  under those conventions.
- Multi-line: summary, blank line, details, then sections. Closing quotes on their own line.
- Class docstring describes the object and its constructor arguments; don't repeat it in `__init__`.
- Module docstring at the top of the file says what the module is for.

## Google Style (recommended)
```python
from decimal import Decimal


def apply_discount(price: Decimal, percent: float, *, floor: Decimal = Decimal(0)) -> Decimal:
    """Return the price after a percentage discount, never below ``floor``.

    The result is quantized to whole cents.

    Args:
        price: Pre-discount unit price in the account currency.
        percent: Discount between 0 and 100 inclusive.
        floor: Lowest price the discount may produce.

    Returns:
        The discounted price.

    Raises:
        ValueError: If ``percent`` is outside 0-100.

    Examples:
        >>> apply_discount(Decimal("20.00"), 25)
        Decimal('15.00')
        >>> apply_discount(Decimal("5.00"), 90, floor=Decimal("1.00"))
        Decimal('1.00')
    """
    if not 0 <= percent <= 100:
        raise ValueError(f"percent must be within 0-100, got {percent}")
    discounted = price * (Decimal(100) - Decimal(str(percent))) / Decimal(100)
    return max(discounted, floor).quantize(Decimal("0.01"))
```
Other sections: `Yields:` for generators, `Attributes:` for classes/dataclasses, `Note:`,
`Warning:`, `See Also:` (NumPy). Document `**kwargs` by the keys you accept.

## NumPy and Sphinx Equivalents
```python
def resample(series, rule, how="mean"):
    """Resample a time series to a new frequency.

    Parameters
    ----------
    series : pandas.Series
        Values indexed by a DatetimeIndex.
    rule : str
        Pandas offset alias such as ``"1h"``.
    how : {"mean", "sum", "max"}, default "mean"
        Aggregation applied per bucket.

    Returns
    -------
    pandas.Series
        The resampled series.
    """

def connect(dsn: str, timeout: float = 5.0) -> "Connection":
    """Open a database connection.

    :param dsn: Connection string, e.g. ``postgresql://host/db``.
    :param timeout: Seconds to wait before giving up.
    :returns: An open connection; close it or use it as a context manager.
    :raises TimeoutError: If the server does not answer in time.
    """
```

## Enforce With Ruff
```toml
[tool.ruff.lint]
extend-select = ["D", "DOC"]          # pydocstyle + pydoclint
ignore = ["D105", "D107"]             # magic methods, __init__ (documented on the class)
preview = true                        # DOC rules are still preview-only

[tool.ruff.lint.pydocstyle]
convention = "google"                 # or "numpy" / "pep257"; disables rules that conflict

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["D", "DOC"]
```
- `D417` flags parameters missing from an existing `Args:` section; it does not fire when the
  section is absent. The preview `DOC` rules catch undocumented returns (`DOC201`), raised
  exceptions (`DOC501`) and documented parameters that no longer exist (`DOC102`).
- Adopting on a legacy codebase: enable rules, run `ruff check --statistics`, fix the cheap
  auto-fixable ones (`ruff check --fix`), and ratchet with per-directory ignores rather than
  blanket `# noqa`.

## Generate API Docs
```yaml
# mkdocs.yml
plugins:
  - search
  - mkdocstrings:
      handlers:
        python:
          paths: [src]
          options:
            docstring_style: google
            show_signature_annotations: true
            separate_signature: true
```
Put `::: pricing.discounts` in a Markdown page. `mkdocs build --strict` fails on griffe warnings
such as "Parameter 'minimum' does not appear in the function signature".
Sphinx instead: `extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon"]` (napoleon parses
Google and NumPy styles), `autodoc_typehints = "description"`, and `sphinx-build -W` to turn warnings into errors.

## Rules
- Keep types in annotations, not duplicated in Google-style docstrings (NumPy style lists them by convention).
- Document behaviour callers depend on: units, ranges, defaults, mutation, I/O, thread safety, exceptions.
- Never let docstrings drift: rename a parameter, update `Args:` in the same commit (the linter enforces it).
- Keep doctest outputs deterministic — no dict ordering surprises, timestamps or memory addresses.
- Don't put behaviour in `__doc__`; `python -OO` strips docstrings.

## Common Mistakes
- **Summary that restates the name.** `"""Get user."""` on `get_user` — say what is returned and when it fails.
- **Mixed styles in one project.** Renderers parse one style; sections from the other appear as plain text.
- **Indentation errors in sections.** Continuation lines must be indented under the parameter, or
  napoleon/griffe merges them into the wrong field.
- **Doctests never run.** Add `--doctest-modules` (and `doctest_optionflags = ["NORMALIZE_WHITESPACE", "ELLIPSIS"]`) to pytest config.
- **D203/D211, D212/D213 conflicts.** Set a `convention` instead of selecting all `D` rules raw.

## Verify
```bash
ruff check --select D,DOC --preview src/
pytest --doctest-modules src/
mkdocs build --strict            # or: sphinx-build -W -b html docs docs/_build/html
python -c "import pricing.discounts as m; help(m.apply_discount)"
```
- Open the rendered page and confirm parameters, return types and examples display as sections.
