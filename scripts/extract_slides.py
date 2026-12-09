"""Extract text and notes without requiring PowerPoint or python-pptx."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import re
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parents[1]
NS = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
source = BASE / 'slides' / 'regularization-validation-pbl.pptx'
out = BASE / 'materials'
out.mkdir(exist_ok=True)
slides = []
with ZipFile(source) as archive:
    for name in sorted((n for n in archive.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml', n)),
                       key=lambda n: int(re.search(r'slide(\d+)', n).group(1))):
        number = int(re.search(r'slide(\d+)', name).group(1))
        root = ET.fromstring(archive.read(name))
        text = '\n'.join(t.text for t in root.findall('.//a:t', NS) if t.text)
        notes_name = f'ppt/notesSlides/notesSlide{number}.xml'
        notes = ''
        if notes_name in archive.namelist():
            root = ET.fromstring(archive.read(notes_name))
            notes = '\n'.join(t.text for t in root.findall('.//a:t', NS) if t.text)
        slides.append({'slide': number, 'text': text, 'notes': notes})

payload = dict(source=str(source.relative_to(BASE)), sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
               note='课件原文与备注；其中的参考数字不代表本次运行结果。图片中的文字未执行 OCR。', slides=slides)
(out / 'slides-extracted.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
md = '# 第12讲课件文字提取\n\n来源：`slides/regularization-validation-pbl.pptx`。正文与备注均保留；参考数字与本次实测结果分开。\n'
for s in slides:
    md += f'\n## 第 {s["slide"]} 页\n\n{s["text"]}\n\n备注：\n\n{s["notes"] or "无"}\n'
(out / '课件逐页提取.md').write_text(md, encoding='utf-8')
print(f'Extracted {len(slides)} slides')
