#
# constants.py
#
from importlib.metadata import PackageNotFoundError, version

PROJECT_NAME = "RuWikiSearch"

try:
    # Единственный источник версии — pyproject.toml.
    PROJECT_VERSION = version("ru-wiki-search")
except PackageNotFoundError:  # запуск из исходников без установки
    PROJECT_VERSION = "0+unknown"
