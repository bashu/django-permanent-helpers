# django-permanent-helpers

[![PyPI version](https://badge.fury.io/py/django-permanent-helpers.svg)](https://badge.fury.io/py/django-permanent-helpers)
[![Python versions](https://img.shields.io/pypi/pyversions/django-permanent-helpers.svg)](https://pypi.python.org/pypi/django-permanent-helpers/)
[![Django versions](https://img.shields.io/pypi/djversions/django-permanent-helpers.svg)](https://pypi.python.org/pypi/django-permanent-helpers/)
[![Tests](https://github.com/bashu/django-permanent-helpers/actions/workflows/test.yml/badge.svg)](https://github.com/bashu/django-permanent-helpers/actions/workflows/test.yml)

django-permanent-helpers makes it easier to work with admin pages of [django-permanent](https://github.com/meteozond/django-permanent) models.

Authored by [Basil Shubin](http://github.com/bashu) (who is available for freelance/contract work), inspired by [django-taggit-helpers](https://github.com/mfcovington/django-taggit-helpers)

## Installation

First install the module, preferably in a virtual environment. It can be installed from PyPI:

```shell
pip install django-permanent-helpers
```

## Setup

First make sure the project is configured for [django-permanent](https://github.com/meteozond/django-permanent).

Then add the following settings:

```python
INSTALLED_APPS += ("django_permanent_helpers",)
```

## Usage

### PermanentModelAdmin

An abstract ModelAdmin which will include deleted objects in its listing and enable un-deleting feature.

```python
from django_permanent_helpers.admin import PermanentModelAdmin


class MyModelAdmin(PermanentModelAdmin):
    pass
```

Mixins that override `get_queryset()` must come before `PermanentModelAdmin`, otherwise they are silently ignored:

```python
class MyModelAdmin(MyMixin, PermanentModelAdmin):
    pass
```

### PermanentModelListFilter

Filter records by their `PERMANENT_FIELD` value, use together with `PermanentModelAdmin` class.

```python
from django_permanent_helpers.admin import PermanentModelAdmin, PermanentModelListFilter


class MyModelAdmin(PermanentModelAdmin):
    list_filter = [PermanentModelListFilter]
```

## Contributing

If you like this module, forked it, or would like to improve it, please let us know!
Pull requests are welcome too. :-)

## License

`django-permanent-helpers` is released under the MIT license.
