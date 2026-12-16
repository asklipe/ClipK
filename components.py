"""Small JSON-compatible flow for exercising reviewed manifest generation."""

Payload = dict[str, int]
Checked = dict[str, int]


def produce() -> Payload:
    return {"value": 21}


def transform(value: Payload) -> Checked:
    return {"value": value["value"] * 2}


def verify(value: Checked) -> bool:
    return value["value"] == 42
