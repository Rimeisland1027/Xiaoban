"""年级学期（册）标识：网页、8092、8096 共用，保证不同册的数据互不混用。

册号形如 g3s（三年级上册）、g6x（六年级下册）。可从课本名、课时号、题号、
知识点号或 curriculum_ref 推出，例如 YW-G3S-U1-L01、EN3S-R1-02-1、
MATH6X-01-P1、yw6x.k001、en.g3s.u1.01。
"""
import re

GRADES = "一二三四五六"
TERMS = {"s": "上册", "x": "下册"}
_CODE = re.compile(r"(?:^|[^0-9a-z])(?:[a-z]*?)g?([1-6])([sx])(?=$|[^0-9a-z])", re.I)
_LABEL = re.compile(r"([一二三四五六])年级([上下])(?:册|学期)?")


def make(grade, term):
    return f"g{grade}{term}"


def describe(book):
    """g6x -> dict(id, grade, term, label)。不认识的册返回 None。"""
    m = re.fullmatch(r"g([1-6])([sx])", book or "")
    if not m:
        return None
    grade = GRADES[int(m[1]) - 1] + "年级"
    term = TERMS[m[2]]
    return dict(id=book, grade=grade, term=term, label=grade + term,
                grade_no=int(m[1]), term_no=1 if m[2] == "s" else 2)


def of(text):
    """从课本名或任意编号推出册号；推不出返回 None。"""
    text = text or ""
    m = _LABEL.search(text)
    if m:
        return make(GRADES.index(m[1]) + 1, "s" if m[2] == "上" else "x")
    m = _CODE.search(text)
    return make(m[1], m[2].lower()) if m else None


def order(book):
    info = describe(book)
    return (info["grade_no"], info["term_no"]) if info else (99, 9)


def listing(books):
    """去重并按年级、学期排序，返回网页筛选用的册列表。"""
    return [describe(b) for b in sorted({b for b in books if describe(b)}, key=order)]
