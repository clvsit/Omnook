"""Local article extraction, with a dependency-free semantic HTML fallback."""
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

_SKIP = {"script", "style", "nav", "footer", "header", "aside", "form", "button", "svg", "noscript", "iframe", "template"}
_BLOCK = {"p", "div", "section", "article", "main", "h1", "h2", "h3", "h4", "blockquote", "li", "pre", "tr"}
_VOID = {"meta", "link", "img", "br", "hr", "input", "source", "wbr", "area", "base", "embed", "param", "track", "col"}


@dataclass
class Element:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)


def text_content(node):
    if isinstance(node, str):
        return node
    if node.tag in _SKIP:
        return ""
    content = "".join(text_content(child) for child in node.children)
    return f"\n{content}\n" if node.tag in _BLOCK else "\n" if node.tag == "br" else content


class ArticleParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Element("root")
        self.stack = [self.root]
        self.candidates = []
        self.title = ""
        self.author = ""
        self.title_node = None

    def handle_starttag(self, tag, attrs):
        if len(self.stack) > 200:
            raise ValueError("HTML nesting is too deep")
        node = Element(tag, dict(attrs))
        self.stack[-1].children.append(node)
        identity = " ".join(str(node.attrs.get(key) or "") for key in ("id", "class", "itemprop"))
        if tag in {"article", "main"} or re.search(r"article[-_]?body|post[-_]?content|entry[-_]?content|js_content|articleBody", identity):
            self.candidates.append(node)
        if tag == "title":
            self.title_node = node
        if tag == "meta":
            key = node.attrs.get("property") or node.attrs.get("name")
            if key == "og:title":
                self.title = node.attrs.get("content") or ""
            if key in {"author", "article:author"}:
                self.author = node.attrs.get("content") or ""
        if tag not in _VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def extract_semantic(raw: bytes):
    encoding = re.search(br'charset\s*=\s*["\x27]?([\w-]+)', raw[:8192], re.I)
    charset = encoding[1].decode("ascii") if encoding else "utf-8"
    try:
        html = raw.decode(charset, errors="replace")
    except LookupError:
        html = raw.decode("utf-8", errors="replace")
    parser = ArticleParser()
    parser.feed(html)
    candidates = parser.candidates
    if not candidates:
        # Without a semantic container, use paragraph-rich containers, not the entire page.
        def walk(node):
            if isinstance(node, str) or node.tag in _SKIP:
                return
            if node.tag == "div" and sum(isinstance(c, Element) and c.tag == "p" for c in node.children) >= 2:
                candidates.append(node)
            for child in node.children:
                walk(child)
        walk(parser.root)
    texts = [text_content(node) for node in candidates]
    text = max(texts, key=len, default="")
    text = "\n\n".join(line.strip() for line in text.splitlines() if line.strip())
    return {"title": parser.title or (text_content(parser.title_node) if parser.title_node else "未命名文章"),
            "author": parser.author, "text": text}
