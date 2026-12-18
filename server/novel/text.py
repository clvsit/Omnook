"""Character counting for Novel Studio. Unicode code points, not English words."""


def count_chars(text: str) -> int:
    return len((text or "").replace("\r\n", "\n"))
