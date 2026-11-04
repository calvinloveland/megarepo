# slop: lang=python n=4
import json
from pathlib import Path

def load(path):
    return json.loads(Path(path).read_text())
#: read a json document from disk

def ranked(document):
    return sorted(document.items(), key=lambda pair: pair[1], reverse=True)
#: sort a mapping by value, highest first
#:: load a json mapping and rank it by value
