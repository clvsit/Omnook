import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup

epub_path = r"D:\10611-一起来粉碎朋友圈养生谣言\YiQiLaiFenSuiPengYouQuan.epub"

book = epub.read_epub(epub_path)

# 按书籍定义的阅读顺序处理
for item_id, _ in book.spine:
    item = book.get_item_with_id(item_id)

    if item and item.get_type() == ebooklib.ITEM_DOCUMENT:
        soup = BeautifulSoup(item.get_content(), "lxml-xml")
        body = soup.find("body")

        if body:
            print(f"\n## {item.get_name()}")

            for tag in body.find_all(
                ["h1", "h2", "h3", "h4", "p", "img"]
            ):
                if tag.name == "img":
                    print("图片：", tag.get("src"))
                else:
                    text = tag.get_text(" ", strip=True)
                    if text:
                        print(text)
