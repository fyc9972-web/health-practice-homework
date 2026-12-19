from pathlib import Path
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


HERE = Path(__file__).resolve().parent
ROOT = HERE
OUT = ROOT / '交付材料' / '课程论文_人源与小鼠TCR序列特征的差异及其稳定性_重修版.docx'
SOURCE = ROOT / 'tools' / '论文正文.md'
FIGDIR = ROOT / 'figures'

BLACK = RGBColor(0, 0, 0)
BODY_FONT = '宋体'
HEAD_FONT = '微软雅黑'
EN_FONT = 'Times New Roman'
HEADER_FILL = '17324D'
ALT_FILL = 'EEF4F6'
BORDER = 'D9D9D9'


def set_run_font(run, name=EN_FONT, east=BODY_FONT, size=None, bold=None, color=BLACK):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), east)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color


def set_para_font(p, size=11, east=BODY_FONT):
    for r in p.runs:
        set_run_font(r, size=size, east=east)


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn('w:shd'))
    if shd is None:
        shd = OxmlElement('w:shd')
        tc_pr.append(shd)
    shd.set(qn('w:fill'), fill)


def set_cell_border(cell, color=BORDER, size='6'):
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in('w:tcBorders')
    if borders is None:
        borders = OxmlElement('w:tcBorders')
        tc_pr.append(borders)
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        tag = 'w:' + edge
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn('w:val'), 'single')
        element.set(qn('w:sz'), size)
        element.set(qn('w:space'), '0')
        element.set(qn('w:color'), color)


def set_cell_margins(cell, top=90, start=100, bottom=90, end=100):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in('w:tcMar')
    if tc_mar is None:
        tc_mar = OxmlElement('w:tcMar')
        tc_pr.append(tc_mar)
    for m, value in [('top', top), ('start', start), ('bottom', bottom), ('end', end)]:
        node = tc_mar.find(qn('w:' + m))
        if node is None:
            node = OxmlElement('w:' + m)
            tc_mar.append(node)
        node.set(qn('w:w'), str(value))
        node.set(qn('w:type'), 'dxa')


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement('w:tblHeader')
    tbl_header.set(qn('w:val'), 'true')
    tr_pr.append(tbl_header)


def keep_row_together(row):
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement('w:cantSplit')
    tr_pr.append(cant_split)


def add_page_field(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    set_run_font(run, size=9)
    begin = OxmlElement('w:fldChar')
    begin.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = ' PAGE '
    separate = OxmlElement('w:fldChar')
    separate.set(qn('w:fldCharType'), 'separate')
    text = OxmlElement('w:t')
    text.text = '1'
    end = OxmlElement('w:fldChar')
    end.set(qn('w:fldCharType'), 'end')
    run._r.extend([begin, instr, separate, text, end])


def add_page_number_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.text = ''
    add_page_field(p)


def set_style_defaults(doc):
    normal = doc.styles['Normal']
    normal.font.name = EN_FONT
    normal._element.rPr.rFonts.set(qn('w:eastAsia'), BODY_FONT)
    normal.font.size = Pt(11)
    normal.font.color.rgb = BLACK
    pf = normal.paragraph_format
    pf.line_spacing = 1.45
    pf.space_after = Pt(4)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for style_name in ('Heading 1', 'Heading 2', 'Title'):
        st = doc.styles[style_name]
        st.font.color.rgb = BLACK
        st.font.name = HEAD_FONT
        st._element.rPr.rFonts.set(qn('w:eastAsia'), HEAD_FONT)


def add_full_width(p, color=None):
    p_pr = p._p.get_or_add_pPr()
    pBdr = p_pr.find(qn('w:pBdr'))
    if pBdr is None:
        pBdr = OxmlElement('w:pBdr')
        p_pr.append(pBdr)
    for edge in ('top', 'left', 'bottom', 'right'):
        el = OxmlElement('w:' + edge)
        el.set(qn('w:val'), 'nil')
        pBdr.append(el)


def build_cover(doc):
    for _ in range(4):
        doc.add_paragraph()
    label = doc.add_paragraph()
    label.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = label.add_run('课 程 论 文')
    set_run_font(r, name=HEAD_FONT, east=HEAD_FONT, size=12, bold=True)

    title = doc.add_paragraph(style='Title')
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(18)
    title.paragraph_format.space_after = Pt(12)
    add_full_width(title)
    r = title.add_run('人源与小鼠TCR序列特征的\n差异及其稳定性研究')
    set_run_font(r, name=HEAD_FONT, east=HEAD_FONT, size=24, bold=True)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.paragraph_format.space_after = Pt(58)
    r = sub.add_run('基于 MixTCRpred 公开数据的人鼠物种来源分类')
    set_run_font(r, name=HEAD_FONT, east=HEAD_FONT, size=14, bold=False)

    for text in ('课程名称：____________________________',
                 '姓    名：____________________________',
                 '学    号：____________________________',
                 '指导教师：____________________________'):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(10)
        r = p.add_run(text)
        set_run_font(r, size=11.5)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(50)
    r = p.add_run('2026 年 12 月')
    set_run_font(r, size=11.5)


def add_heading(doc, text, level):
    p = doc.add_paragraph()
    add_full_width(p)
    pf = p.paragraph_format
    pf.keep_with_next = True
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if level == 0:
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.space_before = Pt(2)
        pf.space_after = Pt(12)
        size = 15
    elif level == 1:
        pf.space_before = Pt(14)
        pf.space_after = Pt(7)
        size = 14
    else:
        pf.space_before = Pt(10)
        pf.space_after = Pt(4)
        size = 12.5
    r = p.add_run(text)
    set_run_font(r, name=HEAD_FONT, east=HEAD_FONT, size=size, bold=True)
    return p


def add_body_para(doc, text, reference=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.line_spacing = 1.45
    pf.space_after = Pt(4)
    if reference:
        pf.left_indent = Pt(18)
        pf.first_line_indent = Pt(-18)
    else:
        pf.first_line_indent = Pt(22)
    r = p.add_run(text.strip())
    set_run_font(r, size=11)
    return p


def add_caption(doc, text, before=3, after=8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.1
    p.paragraph_format.keep_with_next = after < 5
    r = p.add_run(text)
    set_run_font(r, name=HEAD_FONT, east=HEAD_FONT, size=9.5, bold=False)
    return p


def add_figure(doc, filename, caption, width):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run()
    run.add_picture(str(FIGDIR / filename), width=Inches(width))
    add_caption(doc, caption, before=1, after=9)


def style_table(table, widths, font_size=8.5, numeric_cols=None):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    numeric_cols = numeric_cols or set()
    for r_idx, row in enumerate(table.rows):
        keep_row_together(row)
        for c_idx, cell in enumerate(row.cells):
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            cell.width = Inches(widths[c_idx])
            set_cell_border(cell)
            set_cell_margins(cell)
            if r_idx == 0:
                set_cell_shading(cell, HEADER_FILL)
            elif r_idx % 2 == 0:
                set_cell_shading(cell, ALT_FILL)
            for para in cell.paragraphs:
                para.paragraph_format.space_before = Pt(0)
                para.paragraph_format.space_after = Pt(0)
                para.paragraph_format.line_spacing = 1.05
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx in numeric_cols or r_idx == 0 else WD_ALIGN_PARAGRAPH.LEFT
                for run in para.runs:
                    color = RGBColor(255, 255, 255) if r_idx == 0 else BLACK
                    set_run_font(run, name=HEAD_FONT if r_idx == 0 else EN_FONT,
                                 east=HEAD_FONT if r_idx == 0 else BODY_FONT,
                                 size=font_size, bold=(r_idx == 0), color=color)
    set_repeat_table_header(table.rows[0])


def add_table1(doc):
    add_caption(doc, '表1  原始记录、去重配对与单一抗原归属配对', before=7, after=5)
    headers = ['分析范围', '物种', '原始记录', '去重配对', '单一归属', '肽组数', '最大组（占比）']
    rows = [
        ['全部', '人源', '10,036', '8,372', '8,305', '125', '1,491（18.0%）'],
        ['全部', '小鼠', '7,679', '5,772', '5,759', '19', '3,645（63.3%）'],
        ['仅MHC-I', '人源', '9,326', '7,711', '7,646', '109', '1,491（19.5%）'],
        ['仅MHC-I', '小鼠', '3,927', '2,037', '2,024', '13', '537（26.5%）'],
        ['仅MHC-II', '人源', '710', '661', '659', '16', '386（58.6%）'],
        ['仅MHC-II', '小鼠', '3,752', '3,735', '3,735', '6', '3,645（97.6%）'],
    ]
    table = doc.add_table(rows=1, cols=len(headers))
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    for row in rows:
        cells = table.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = v
    style_table(table, [0.85, 0.5, 0.75, 0.75, 0.8, 0.55, 1.55], numeric_cols={2,3,4,5,6})
    add_caption(doc, '注：单一归属指在当前范围内只对应一种抗原肽；MHC-II仅作样本结构说明，不纳入分类模型。', before=3, after=9)


def add_table2(doc):
    add_caption(doc, '表2  不同验证场景下的折外分类表现', before=8, after=5)
    headers = ['场景', '模型', '平衡准确率（95%区间）', '按肽等权', 'AUC']
    rows = [
        ['按肽分组', '仅长度', '0.466（0.400–0.576）', '0.484', '0.459'],
        ['按肽分组', '逻辑回归', '0.774（0.651–0.806）', '0.673', '0.853'],
        ['按肽分组', '随机森林', '0.768（0.735–0.834）', '0.770', '0.893'],
        ['随机划分', '仅长度', '0.544（0.486–0.617）', '0.539', '0.568'],
        ['随机划分', '逻辑回归', '0.823（0.715–0.853）', '0.704', '0.903'],
        ['随机划分', '随机森林', '0.910（0.852–0.924）', '0.824', '0.975'],
        ['仅MHC-I', '仅长度', '0.531（0.422–0.624）', '0.536', '0.523'],
        ['仅MHC-I', '逻辑回归', '0.715（0.653–0.773）', '0.671', '0.788'],
        ['仅MHC-I', '随机森林', '0.746（0.677–0.826）', '0.679', '0.913'],
        ['排除最大组', '仅长度', '0.509（0.416–0.596）', '0.517', '0.491'],
        ['排除最大组', '逻辑回归', '0.721（0.663–0.765）', '0.676', '0.790'],
        ['排除最大组', '随机森林', '0.737（0.663–0.814）', '0.705', '0.910'],
    ]
    table = doc.add_table(rows=1, cols=len(headers))
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    for row in rows:
        cells = table.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = v
    style_table(table, [1.0, 1.0, 1.8, 0.95, 0.75], font_size=8.5, numeric_cols={1,2,3,4})
    add_caption(doc, '注：多数类基线在三类场景中的平衡准确率均为0.500，故未单列。区间来自按物种整组重抽抗原肽1,000次的配对百分位法，不重新拟合模型。', before=3, after=9)


FIGURES = {
    '@@FIG1@@': ('fig1_data_overview.png', '图1  数据构成与最大肽组占比。A：原始记录中MHC-I与MHC-II的构成；B：单一抗原归属配对中最大肽组的占比。', 6.25),
    '@@FIG2@@': ('fig2_length_distributions.png', '图2  CDR3α与CDR3β长度相对频率。上排为全部去重配对，下排为仅MHC-I先筛选后再去重的配对；虚线表示按配对加权的组均值。', 6.0),
    '@@FIG3@@': ('fig3_composition_differences.png', '图3  平均氨基酸组成差（人源减小鼠，百分点）。上排为全部范围，下排为仅MHC-I；颜色表示方向，空心点表示Benjamini–Hochberg校正后q≥0.05。', 6.0),
    '@@FIG4@@': ('fig4_roc.png', '图4  不同验证场景下的折外ROC曲线。图例数字为AUC；虚线为随机猜测对角线。', 5.25),
    '@@FIG5@@': ('fig5_performance.png', '图5  平衡准确率及按抗原肽整组重抽样的95%区间。A为按配对加权，B为每种抗原肽等权；水平虚线0.5为两类平衡时的随机水平。', 6.25),
}


def add_toc_if_needed(doc):
    # A short print-ready contents list without cached page numbers.
    p = add_heading(doc, '目录', 1)
    items = ['摘要', '1 引言', '2 材料与方法', '3 结果', '4 讨论', '5 结论', '参考文献', '附录A 数据与结果文件索引', '附录B AI使用与核验记录']
    for item in items:
        q = doc.add_paragraph()
        q.paragraph_format.left_indent = Pt(10)
        q.paragraph_format.space_after = Pt(2)
        r = q.add_run(item)
        set_run_font(r, size=10.5)


def build():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11)
    sec.top_margin = Inches(0.78)
    sec.bottom_margin = Inches(0.72)
    sec.left_margin = Inches(0.92)
    sec.right_margin = Inches(0.92)
    sec.header_distance = Inches(0.36)
    sec.footer_distance = Inches(0.32)
    sec.different_first_page_header_footer = True
    set_style_defaults(doc)

    header = sec.header.paragraphs[0]
    header.text = '人源与小鼠TCR序列特征的差异及其稳定性研究'
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for r in header.runs:
        set_run_font(r, name=HEAD_FONT, east=HEAD_FONT, size=8.5)
    add_page_number_footer(sec)

    build_cover(doc)
    doc.add_page_break()

    lines = SOURCE.read_text(encoding='utf-8').splitlines()
    section = ''
    inserted_toc = False
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith('## '):
            title = line[3:].strip()
            if title in ('参考文献', '附录A 数据与结果文件索引', '附录B AI使用与核验记录'):
                doc.add_page_break()
            add_heading(doc, title, 1)
            section = title
            continue
        if line.startswith('### '):
            add_heading(doc, line[4:].strip(), 2)
            continue
        if line.startswith('# '):
            title = line[2:].strip()
            add_heading(doc, title, 0)
            section = title
            if title == '摘要' and not inserted_toc:
                inserted_toc = True
                doc.add_paragraph()
            continue
        if line == '@@TABLE1@@':
            add_table1(doc)
            continue
        if line == '@@TABLE2@@':
            add_table2(doc)
            continue
        if line in FIGURES:
            add_figure(doc, *FIGURES[line])
            continue
        add_body_para(doc, line, reference=(section == '参考文献' and line.startswith('[')))

    # Metadata and document properties.
    props = doc.core_properties
    props.title = '人源与小鼠TCR序列特征的差异及其稳定性研究'
    props.subject = '基于 MixTCRpred 公开数据的人鼠物种来源分类'
    props.author = '作者'
    props.keywords = 'TCR; CDR3; 跨物种比较; 机器学习; 分组交叉验证'
    props.comments = '由重修版/run.py与重修版/figures.py生成的复核结果表编排'
    doc.save(OUT)
    print(OUT)


if __name__ == '__main__':
    build()

