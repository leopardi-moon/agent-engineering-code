@dataclass
class Tool:
    name: str
    description: str        # written for the model
    params: dict[str, dict] # JSON-Schema properties
    fn: Callable[..., str]  # implementation
    effect: str = "read"    # read|write|execute|
                            # external

    @property
    def schema(self) -> dict:
        return {"type": "object",
                "properties": self.params,
                "required": list(self.params),
                "additionalProperties": False}
