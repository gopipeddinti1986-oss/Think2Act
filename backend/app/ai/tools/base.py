"""Only expose proposal schemas to providers. AIService owns confirmed writes."""
from typing import Any


class BaseTool:
    name: str
    description: str
    parameters: dict[str, Any]

    @classmethod
    def definition(cls):
        return {"name": cls.name, "description": cls.description, "parameters": cls.parameters}
