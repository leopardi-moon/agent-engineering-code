def edit_file(self, path, old, new) -> str:
    target = self.resolve(path)
    text = target.read_text()
    n = text.count(old)
    if n != 1:  # an error the model can act on
        raise ValueError(
            f"'old' must occur exactly once; "
            f"found {n}. Include more context.")
    target.write_text(text.replace(old, new))
    return f"edited {path}"
