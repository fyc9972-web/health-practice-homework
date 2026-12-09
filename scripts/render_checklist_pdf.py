"""Render the shared checklist content directly to a standalone Chinese PDF."""
from pathlib import Path
import html
import json
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / '.deps'))
import pymupdf

OUT = BASE / 'results'
content = json.loads((OUT / 'checklist-content.json').read_text(encoding='utf-8'))
archive = pymupdf.Archive([str(BASE), 'C:/Windows/Fonts'])
css = '''
@font-face {font-family: yahei; src: url(msyh.ttc);}
* {font-family: yahei; color: #233843;}
body {font-size:9.5pt; line-height:1.3;}
h1 {font-size:17pt; margin:0 0 5pt 0; color:#173d4d;}
h2 {font-size:10.7pt; margin:8pt 0 4pt; color:#147d92;}
p {margin:0 0 6pt;}
.sub {font-size:8.5pt; color:#617b88; margin-bottom:10pt;}
.caption {font-size:7.5pt; color:#617b88; margin:2pt 0 5pt;}
table {border-collapse:collapse; width:100%; font-size:8.3pt; margin:3pt 0 6pt;}
td, th {border:0.5pt solid #cad8de; padding:4pt; vertical-align:middle;}
th {background:#173d4d; color:white; text-align:left;}
tr:nth-child(even) {background:#f0f5f7;}
img {display:block; width:100%;}
'''
e = html.escape
pdf = pymupdf.open()
layout = []
for idx, section in enumerate(content):
    fragments = [f'<h1>{e(section["title"])}</h1>', f'<p class="sub">{e(section["subtitle"])}</p>']
    for b in section['blocks']:
        if b[0] == 'p': fragments.append(f'<p>{e(b[1])}</p>')
        elif b[0] == 'h': fragments.append(f'<h2>{e(b[1])}</h2>')
        elif b[0] == 'image':
            fragments.append(f'<img src="results/figures/{b[1]}.png"><p class="caption">{e(b[2])}</p>')
        elif b[0] == 'table':
            fragments.append('<table><tr>'+''.join(f'<th>{e(str(v))}</th>' for v in b[1])+'</tr>')
            fragments.extend('<tr>'+''.join(f'<td>{e(str(v))}</td>' for v in row)+'</tr>' for row in b[2])
            fragments.append('</table>')
    page = pdf.new_page(width=595.28, height=841.89)
    spare, scale = page.insert_htmlbox(pymupdf.Rect(47, 50, 548, 793), ''.join(fragments), css=css, archive=archive)
    assert spare >= 0, f'Content overflow on page {idx+1}'
    page.insert_htmlbox(pymupdf.Rect(47, 21, 548, 43),
                        '<span style="font-size:7.5pt;color:#617b88">生物医学数据科学 / LESSON 12　　课堂完成清单</span>',css=css,archive=archive)
    page.insert_htmlbox(pymupdf.Rect(47, 808, 548, 829),
                        f'<div style="text-align:right;font-size:7.5pt;color:#617b88">正则化与验证策略 · {idx+1} / {len(content)}</div>',css=css,archive=archive)
    layout.append(dict(page=idx+1,title=section['title'],scale=scale,spare_height=spare))
pdf.set_toc([[1, p['title'], i+1] for i,p in enumerate(content)])
pdf.set_metadata({'title':'第12讲课堂完成清单：正则化与验证策略','author':'课堂实践',
                  'subject':'E1–E3实测结果、知识讲解与Q4验证方案'})
pdf.subset_fonts()
pdf.save(OUT / '第12讲_课堂完成清单.pdf', garbage=4, deflate=True)
(OUT / 'pdf-layout-check.json').write_text(json.dumps(layout,ensure_ascii=False,indent=2),encoding='utf-8')
preview = OUT / 'previews'
preview.mkdir(exist_ok=True)
for i in [0,3,6,7,9,10]:
    pdf[i].get_pixmap(matrix=pymupdf.Matrix(1.25,1.25)).save(preview / f'page-{i+1:02d}.png')
print(f'PDF generated: {len(pdf)} pages; minimum content scale {min(p["scale"] for p in layout):.3f}')
