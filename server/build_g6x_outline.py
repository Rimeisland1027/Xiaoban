"""Build the sixth-grade knowledge outline: subject → unit → group → point, plus point relations.

The outline is what the knowledge-tree page draws. It is rebuilt from the reviewed banks:

- 语文：单元和课文取自题库的 unit_no 与课文标题；
- 数学：单元取自题库，单元内按教材小节分组（见 MATH_GROUPS）；先修关系取自知识点的 requires；
- 英语：单元取自题库，单元内按教材板块分组（见 ENGLISH_GROUPS）。

跨课的先修、相关关系写在 RELATIONS 里，每条都要有一句依据。

用法: python server/build_g6x_outline.py            # 重写 knowledge_base/g6x_knowledge_outline.json
      python server/build_g6x_outline.py --check    # 只校验，不写文件
"""
import argparse
import json
from pathlib import Path
import re

import grade6_review

KB_DIR = Path(__file__).resolve().parents[1] / "knowledge_base"
OUTPUT = KB_DIR / "g6x_knowledge_outline.json"

CHINESE_UNITS = {
    1: ("第一单元", "民风民俗"),
    2: ("第二单元", "外国文学名著"),
    3: ("第三单元", "表达真情实感"),
    4: ("第四单元", "理想和信念"),
    5: ("第五单元", "科学精神"),
    6: ("第六单元", "难忘小学生活"),
}
# 书末「古诗词诵读」一课有 14 个知识点，按要做的事分成四组。
CHINESE_SPLITS = {
    "YW6X-FULL-GS": (
        ("读准字音", ("k104", "k105")),
        ("诗意与情感", ("k106", "k107")),
        ("背诵 · 前五首", ("k108.1", "k108.2", "k108.3", "k108.4", "k108.5")),
        ("背诵 · 后五首", ("k109.1", "k109.2", "k109.3", "k109.4", "k109.5")),
    ),
}

MATH_UNITS = (
    ("负数", "", (
        ("认识负数", ("k001", "k002")),
        ("负数的应用", ("k003", "k004", "k005")),
    )),
    ("百分数（二）", "", (
        ("折扣", ("k006", "k007", "k008", "k013")),
        ("成数", ("k009", "k010")),
        ("税率和利率", ("k011", "k012")),
    )),
    ("圆柱与圆锥", "", (
        ("圆柱的认识", ("k014", "k015", "k016")),
        ("圆柱的表面积", ("k017", "k018", "k019")),
        ("圆柱的体积", ("k020", "k021", "k022", "k023", "k024")),
        ("圆锥", ("k025", "k026", "k027", "k028")),
    )),
    ("比例", "", (
        ("比例的意义和基本性质", ("k029", "k030", "k031", "k032")),
        ("正比例和反比例", ("k033", "k043.o", "k035", "k034", "k041", "k042")),
        ("比例尺和图形放缩", ("k036", "k037", "k038", "k039", "k040.o")),
        ("自行车里的数学", ("k044",)),
    )),
    ("鸽巢问题", "数学广角", (
        ("鸽巢问题", ("k045", "k046")),
    )),
    ("整理和复习", "", (
        ("数的认识", ("k047", "k048", "k049")),
        ("数的运算", ("k068.o", "k050", "k051", "k052")),
        ("式与方程、比", ("k053", "k054", "k055")),
        ("图形与几何", ("k056", "k057", "k058", "k059", "k060", "k061.o", "k062")),
        ("统计与概率", ("k063", "k064", "k065")),
        ("数学思考", ("k066", "k070", "k067")),
        ("有趣的平衡", ("k069",)),
    )),
)

ENGLISH_UNITS = (
    ("Unit 1", "How tall are you?", (
        ("A 身高与比较", ("u1.03", "u1.01", "u1.02")),
        ("B 体重与尺码", ("u1.06", "u1.04", "u1.05")),
        ("读写", ("u1.07", "u1.08")),
        ("语法与故事", ("u1.09", "u1.10")),
    )),
    ("Unit 2", "Last weekend", (
        ("A 周末过得怎样", ("u2.04", "u2.01", "u2.02")),
        ("B 做过的事", ("u2.05", "u2.06", "u2.03")),
        ("读写", ("u2.07", "u2.08")),
        ("语法与故事", ("u2.09", "u2.10")),
    )),
    ("Unit 3", "Where did you go?", (
        ("A 发生了什么", ("u3.04", "u3.01", "u3.02")),
        ("B 假期出行", ("u3.05", "u3.03")),
        ("读写", ("u3.06", "u3.07")),
        ("语法与故事", ("u3.08", "u3.09")),
    )),
    ("Unit 4", "Then and now", (
        ("A 学校的变化", ("u4.03", "u4.01")),
        ("B 我的变化", ("u4.04", "u4.02")),
        ("读写", ("u4.05", "u4.06")),
        ("语法与故事", ("u4.07", "u4.08")),
    )),
    ("Recycle", "Mike's happy days", (
        ("语法回顾", ("rc.01", "rc.03", "rc.04", "rc.06", "rc.06s")),
        ("表达与讲述", ("rc.02", "rc.05s", "rc.09", "rc.10")),
        ("阅读", ("rc.05", "rc.07", "rc.08", "rc.12")),
    )),
)

# (前置, 后续, 依据)：学会前一个，才好学后一个。
PREREQUISITES = {
    "yw6x": (
        ("k012", "k013", "先读懂诗句的意思，才能体会诗里的思念"),
        ("k012", "k015", "先读懂诗句的意思，才能认出表达思念的诗句"),
        ("k024", "k025", "先会背《长歌行》，再理解和运用其中的名句"),
        ("k027", "k028", "先理清鲁滨逊经历的事，才能说他克服的困难和心态变化"),
        ("k027", "k036", "先会读梗概，再学写梗概"),
        ("k048", "k049", "先理出心情变化，才能体会情感怎样融在叙述里"),
        ("k043", "k050", "《匆匆》直接抒情是比较两种表达方式的一方"),
        ("k049", "k050", "《那个星期天》融情于事是比较两种表达方式的另一方"),
        ("k050", "k051", "先分清两种表达方式，再口头说出不同心情下的感受"),
        ("k055", "k056", "先读懂诗句的意思，才能体会托物言志"),
        ("k056", "k074", "先在古诗里体会托物言志，再看事物怎样被赋予人的品格"),
        ("k061", "k075", "先在课文里从描写体会人物，再总结外貌神态描写的作用"),
        ("k062", "k073", "先在课文里体会首尾呼应，再总结开头和结尾的作用"),
        ("k078", "k079", "先读懂文言字句，才能说《学弈》的故事和道理"),
        ("k078", "k080", "先读懂文言字句，才能说两小儿的观点和理由"),
        ("k078", "k095", "先会借注释读文言，再用学过的字义推想词语"),
        ("k083", "k084", "先找出证明观点的事例，再看事例是按什么顺序写的"),
        ("k083", "k085", "先弄清事例和观点的联系，才能理解题目并说启发"),
        ("k106", "k107", "先读懂诗句的意思，才能体会情感和关键字的妙处"),
    ),
    "en6x": (
        ("u1.03", "u1.02", "先认识 taller、older 这些词，才能用比较级比较两个人"),
        ("u1.03", "u1.09", "先见过比较级的词，再归纳变化规则"),
        ("u1.06", "u1.09", "先见过比较级的词，再归纳变化规则"),
        ("u1.02", "u1.07", "短文里要读懂比较两者的句子"),
        ("u1.07", "u1.08", "先找到文中的信息，再作推断"),
        ("u2.04", "u2.02", "先会说这些过去式短语，才能回答做过什么"),
        ("u2.05", "u2.02", "先会说这些过去式短语，才能回答做过什么"),
        ("u2.02", "u2.03", "先会用过去式陈述，再学 Did you …? 的问答"),
        ("u2.04", "u2.09", "先见过 cleaned、washed 这些词，再归纳 -ed 的规则"),
        ("u2.02", "u2.07", "信里用过去式讲做过的事"),
        ("u2.07", "u2.08", "先找到文中的信息，再作推断"),
        ("u2.02", "u3.02", "先会问答做过什么，再问答去了哪里"),
        ("u2.09", "u3.08", "先掌握规则动词过去式，再记不规则变化"),
        ("u3.02", "u3.03", "先说去了哪里，再说怎么去的"),
        ("u3.04", "u3.08", "rode、went 就是不规则过去式的例子"),
        ("u3.05", "u3.08", "ate、took、bought 就是不规则过去式的例子"),
        ("u3.02", "u3.06", "日记里用过去式讲去了哪里、做了什么"),
        ("u3.06", "u3.07", "先找到文中的信息，再作推断"),
        ("u3.08", "u4.01", "先掌握 was、were，才能描述过去有什么"),
        ("u4.03", "u4.01", "先认识这些地点和时间词，才能描述学校的变化"),
        ("u4.04", "u4.02", "先会说这些活动，才能描述自己的变化"),
        ("u4.01", "u4.07", "先会分别描述过去和现在，再用 was 和 is 对比"),
        ("u4.05", "u4.06", "先找到文中的信息，再作推断"),
        ("u1.09", "rc.06", "先掌握比较级，再学最高级"),
        ("rc.06", "rc.06s", "先读懂 the biggest，再自己用它表达"),
        ("u2.02", "rc.05", "先掌握过去式，才能读懂讲过去一天的短文"),
        ("rc.05", "rc.05s", "先读懂按顺序的讲述，再自己按顺序讲"),
    ),
}

# (甲, 乙, 依据)：两个知识点练的是同一种本领，或者互相照应。
RELATED = {
    "yw6x": (
        ("k002", "k003", "梳理顺序和分清详略，都是在看课文怎样安排内容"),
        ("k003", "k008", "两课都在学分清主次、体会详写的好处"),
        ("k002", "k060", "都是按时间顺序梳理内容"),
        ("k012", "k055", "都是借注释读懂古诗"),
        ("k055", "k106", "都是借注释读懂古诗"),
        ("k012", "k078", "读古诗和读文言文都要借助注释"),
        ("k018", "k069", "都是抓住主要情节简要复述"),
        ("k028", "k032", "都是评价名著里的人物"),
        ("k032", "k033", "都是评价名著里的人物"),
        ("k035", "k041", "都是交流读整本书的收获"),
        ("k043", "k044", "《匆匆》里表达感受的两种写法"),
        ("k049", "k052", "都是体会文章怎样表达真情"),
        ("k061", "k068", "都是从神态、言行描写体会人物品质"),
        ("k064", "k066", "名句是理解全文论述的关键"),
        ("k070", "k071", "读同一组阅读材料的两种方法"),
        ("k040", "k076", "都是积累名言、俗语并学着用"),
        ("k076", "k098", "都是积累名言、俗语并学着用"),
        ("k080", "k092", "两小儿各讲观点和理由，辩论也要这样说"),
        ("k088", "k089", "读同一篇课文的两个角度"),
        ("k090", "k091", "读同一篇科幻小说的两个角度"),
        ("k099", "k102", "回忆往事和写赠言，都是和小学生活告别"),
        ("k104", "k105", "都是读准古诗词里的字音"),
    ),
    "en6x": (
        ("u1.01", "u1.04", "问身高和问体重是同一类问句"),
        ("u1.04", "u1.05", "问体重和问鞋码是同一类问句"),
        ("u1.03", "u1.06", "同一单元的两组比较级词汇"),
        ("u2.04", "u2.05", "同一单元的两组过去式短语"),
        ("u3.04", "u3.05", "同一单元的两组过去式短语"),
        ("u2.06", "u4.03", "都是表示过去时间的说法"),
        ("u4.01", "u4.02", "都是对比过去和现在"),
        ("rc.02", "u1.02", "描述外貌会用到比较高矮胖瘦的词"),
        ("rc.03", "rc.04", "一般现在时和现在进行时放在一起辨别"),
        ("rc.08", "rc.10", "告别会的邀请和告别时说的话"),
    ),
}


def kp(prefix, short):
    return f"{prefix}.{short}"


def stable(raw_id):
    return raw_id.lower().replace("-", ".")


def read_bank(name):
    raw = json.loads((KB_DIR / name).read_text(encoding="utf-8"))
    points = {stable(p["kp_id"]): p
              for p in json.loads((KB_DIR / name.replace(".json", "_points.json"))
                                  .read_text(encoding="utf-8"))["知识点"]}
    unit = grade6_review.prepare_unit(raw["unit"])
    asked = {}                      # lesson_id → 出过题的知识点，按首次出现的先后
    for lesson in unit["lessons"]:
        seen = asked.setdefault(lesson["lesson_id"], [])
        for period in lesson["periods"]:
            for module in period["modules"]:
                for question in module["questions"]:
                    point = stable(question["kp_id"])
                    if point not in seen:
                        seen.append(point)
    return unit, points, asked


def group(group_id, title, points, note=""):
    return dict(id=group_id, title=title, note=note, points=list(points))


def chinese():
    unit, points, asked = read_bank("yuwen_g6x_v13.json")
    units = {}
    for lesson in unit["lessons"]:
        number = lesson["unit_no"] if isinstance(lesson["unit_no"], int) else 7
        title, theme = CHINESE_UNITS.get(number, ("古诗词诵读", "书末诵读"))
        home = units.setdefault(number, dict(id=f"chinese.u{number}", title=title, theme=theme, groups=[]))
        lesson_id = lesson["lesson_id"]
        slug = lesson_id.removeprefix("YW6X-FULL-").lower()
        splits = CHINESE_SPLITS.get(lesson_id)
        if splits:
            for index, (name, shorts) in enumerate(splits, 1):
                home["groups"].append(group(f"chinese.{slug}.{index}", name, (kp("yw6x", s) for s in shorts)))
        else:
            number_text = f"第 {lesson['lesson_no']} 课" if isinstance(lesson["lesson_no"], int) else ""
            home["groups"].append(group(f"chinese.{slug}", lesson["title"], asked[lesson_id], number_text))
    return dict(id="chinese", title="语文", units=[units[key] for key in sorted(units)]), points, asked


def curated(subject, title, bank, prefix, plan):
    _, points, asked = read_bank(bank)
    units = []
    for unit_no, (name, theme, groups) in enumerate(plan, 1):
        units.append(dict(id=f"{subject}.u{unit_no}", title=name, theme=theme, groups=[
            group(f"{subject}.u{unit_no}.{index}", group_title, (kp(prefix, s) for s in shorts))
            for index, (group_title, shorts) in enumerate(groups, 1)]))
    return dict(id=subject, title=title, units=units), points, asked


def math_requirements(points):
    """数学知识点自带 requires：K 开头的是本册知识点（先修），其余是前册内容。"""
    edges, earlier = [], {}
    for point_id, meta in points.items():
        for item in meta.get("requires") or ():
            match = re.fullmatch(r"K(\d{3})(-O)?", item)
            if match:
                source = kp("ma6x", "k" + match[1] + (".o" if match[2] else ""))
                edges.append((source, point_id, "题库知识点表标注的先修内容"))
            else:
                earlier.setdefault(point_id, []).append(item)
    return edges, earlier


def build():
    subjects, titles, in_outline, live = [], {}, {}, set()
    math_points = {}
    for subject, points, asked in (
            chinese(),
            curated("math", "数学", "shuxue_g6x_v13.json", "ma6x", MATH_UNITS),
            curated("english", "英语", "yingyu_g6x_v13.json", "en6x", ENGLISH_UNITS)):
        subjects.append(subject)
        asked_points = {point for lesson in asked.values() for point in lesson}
        live |= asked_points
        for unit in subject["units"]:
            for item in unit["groups"]:
                for point in item["points"]:
                    if point in in_outline:
                        raise ValueError(f"{point} 出现在两个分组里：{in_outline[point]}、{item['id']}")
                    if point not in asked_points:
                        raise ValueError(f"{point} 在题库里没有题，不能放进目录（{item['id']}）")
                    in_outline[point] = item["id"]
                    titles[point] = points[point]["name"]
        if subject["id"] == "math":
            math_points = {key: value for key, value in points.items() if key in asked_points}
    missing = live - set(in_outline)
    if missing:
        raise ValueError("题库里出过题、目录里却没有的知识点：" + "、".join(sorted(missing)))

    required, earlier = math_requirements(math_points)
    relations, seen = [], set()

    def add(source, target, relation, note):
        if relation == "related" and source > target:
            source, target = target, source
        for point in (source, target):
            if point not in in_outline:
                raise ValueError(f"关系里的知识点不在目录中：{point}")
        key = frozenset((source, target))
        if source == target or key in seen:
            raise ValueError(f"重复或自指的关系：{source} — {target}")
        seen.add(key)
        relations.append(dict(source=source, target=target, relation=relation, note=note))

    for source, target, note in required:
        add(source, target, "prerequisite", note)
    for prefix, rows in PREREQUISITES.items():
        for source, target, note in rows:
            add(kp(prefix, source), kp(prefix, target), "prerequisite", note)
    for prefix, rows in RELATED.items():
        for left, right, note in rows:
            add(kp(prefix, left), kp(prefix, right), "related", note)
    check_acyclic(relations)
    relations.sort(key=lambda row: (row["relation"], row["source"], row["target"]))
    return dict(schema_version=1, book="六年级下册", subjects=subjects, titles=titles,
                relations=relations, earlier=earlier)


def check_acyclic(relations):
    following = {}
    for row in relations:
        if row["relation"] == "prerequisite":
            following.setdefault(row["source"], []).append(row["target"])
    state = {}

    def visit(node, trail):
        if state.get(node) == 1:
            raise ValueError("先修关系成环：" + " → ".join((*trail, node)))
        if state.get(node) == 2:
            return
        state[node] = 1
        for target in following.get(node, ()):
            visit(target, (*trail, node))
        state[node] = 2

    for node in list(following):
        visit(node, ())


def dump(outline):
    return json.dumps(outline, ensure_ascii=False, indent=1) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只校验，并核对现有文件是否最新")
    args = parser.parse_args()
    outline = build()
    text = dump(outline)
    groups = sum(len(unit["groups"]) for subject in outline["subjects"] for unit in subject["units"])
    summary = dict(points=len(outline["titles"]), groups=groups,
                   units=sum(len(subject["units"]) for subject in outline["subjects"]),
                   relations=len(outline["relations"]))
    if args.check:
        summary["up_to_date"] = OUTPUT.is_file() and OUTPUT.read_text(encoding="utf-8") == text
    else:
        OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
