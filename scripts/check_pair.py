"""Compare both exam PDFs with one header per line in a UTF-8 manifest."""
import argparse
from pathlib import Path
import pymupdf as pdf

def compact(value):
    return ''.join(value.split())

def problems(path, expected, questions=False):
    with pdf.open(path) as document:
        if len(document) != len(expected):
            yield f"页数 {len(document)}，应为 {len(expected)}"
        for number, page in enumerate(document, 1):
            width, height = page.rect.width, page.rect.height
            spans = [s for b in page.get_text("dict", flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)["blocks"]
                     for line in b.get("lines", []) for s in line["spans"] if compact(s["text"])]
            top = [s for s in spans if s["bbox"][1] < 65]
            bottom = [s for s in spans if s["bbox"][1] > height-59]
            body = [s for s in spans if s not in top and s not in bottom]
            head = compact("".join(s["text"] for s in sorted(top,key=lambda x:x["bbox"][0])))
            foot = compact("".join(s["text"] for s in bottom))
            if number <= len(expected) and head != expected[number-1]:
                yield f"第 {number} 页页眉为 {head}，应为 {expected[number-1]}"
            if foot != str(number):
                yield f"第 {number} 页页脚为 {foot}"
            if questions and number <= len(expected):
                label = expected[number-1].rsplit("第", 1)[-1].removesuffix("题") + "、"
                if not compact("".join(s["text"] for s in body)).startswith(label):
                    yield f"第 {number} 页正文应以 {label} 开头"
            for where, low, high in (("页眉下方", 60, 80), ("页脚上方", height-70, height-45)):
                rules = []
                for shape in page.get_drawings():
                    rect = shape["rect"]
                    if rect.width < width * 0.7 or rect.height > 2 or not low <= rect.y0 <= high:
                        continue
                    thickness = shape.get("width") or rect.height
                    ink = shape.get("fill") or shape.get("color")
                    if abs(rect.x0-65.2)>2 or abs(width-rect.x1-65.2)>2 or not 0.4<=thickness<=0.6 or not ink or any(ink):
                        yield f"第 {number} 页{where}横线宽度、颜色或位置异常"
                    rules.append(rect)
                if len(rules) != 1:
                    yield f"第 {number} 页{where}应有一条单横线，检测到 {len(rules)} 条"
                else:
                    # Some math fonts report a taller box than the visible symbol.
                    y = rules[0].y0
                    for offset in (-2, 1):
                        strip = pdf.Rect(60, y+offset, width-60, y+offset+1)
                        pixels = page.get_pixmap(matrix=pdf.Matrix(3,3), colorspace=pdf.csGRAY, clip=strip)
                        if min(pixels.samples) < 225:
                            yield f"第 {number} 页{where}横线与内容距离过近，请检查"
                            break
            if not body:
                yield f"第 {number} 页未检出正文，请核对"
            if any(s["color"] != 0 for s in spans):
                yield f"第 {number} 页文字非纯黑"
            if any(s["bbox"][0] < 44 or s["bbox"][2] > width-44 or s["bbox"][3] > height-65 for s in body):
                yield f"第 {number} 页正文超出安全边距"
            if not any('kaiti' in f[3].lower() or 'simkai' in f[3].lower() or 'kai' in f[3].lower()
                       for f in page.get_fonts()):
                yield f"第 {number} 页未检出楷体，请核对嵌入字体"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('questions', type=Path)
    parser.add_argument('solutions', type=Path)
    parser.add_argument('manifest', type=Path)
    args = parser.parse_args()
    expected = [compact(line) for line in args.manifest.read_text(encoding='utf-8-sig').splitlines() if compact(line)]
    if not expected:
        parser.error("页眉清单为空")
    errors = [f"{p.name} {msg}" for p in (args.questions,args.solutions) for msg in problems(p, expected, p == args.questions)]
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"两册各 {len(expected)} 页，逐页核对通过。")

if __name__ == '__main__':
    main()
