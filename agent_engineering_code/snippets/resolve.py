def resolve(self, rel: str) -> Path:
    path = (self.root / rel).resolve()
    if not path.is_relative_to(self.root):
        raise PermissionError(
            f"{rel!r} is outside the workspace")
    return path
