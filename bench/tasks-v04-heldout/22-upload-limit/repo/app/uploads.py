from app import config

CFG = config.load()
LIMIT = config.max_upload_bytes(CFG)


class TooLarge(Exception):
    pass


def accept(filename, size_bytes):
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in CFG["upload"]["allowed"]:
        raise ValueError(f"file type {ext} not allowed")
    if size_bytes > LIMIT:
        raise TooLarge(f"{filename} is larger than {CFG['upload']['max_mb']} MB")
    return True
