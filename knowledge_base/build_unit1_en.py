# -*- coding: utf-8 -*-
"""
人教PEP（2012年版，三年级起点）英语三年级上册 Unit 1 Hello! 知识模块与题库
单一数据源 → 生成 JSON（AI查阅）+ SQLite（机器人查询）+ Markdown（人工审阅）

语音优先设计（语音为主、屏显辅助）：
1. 题干即口播稿：stem 可直接 TTS 朗读（中文指令 + 英文内容），不看屏幕也能听懂。
2. 屏显仅辅助：screen_assist 给出可选的单词卡/图片/课文页，不承载作答必需信息。
3. 答案可口述：全部答案为单词、短句、字母、数字或中文，无书写/连线/圈画类笔头任务。
4. 选择题选项口播：选项以 A/B/C 读进题干，孩子说字母或内容均可判对。
5. 语音判分容错：accept 覆盖大小写/空格变体（引擎归一化）；英文答案不收中文谐音，
   谐音作答判模糊并提示用英文再说一遍。
6. 动作题以口述判分：Let's do 类题目的动作是附加活动，判分只看口述内容。

用法：python build_unit1_en.py
"""
import io
import json
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
JSON_PATH = os.path.join(HERE, 'yingyu_pep_g3s_unit1.json')
DB_PATH = os.path.join(HERE, 'yingyu_pep_g3s_unit1.db')
MD_PATH = os.path.join(HERE, '英语第一单元知识模块与题库.md')

DIFF_LABELS = {1: '识记入门', 2: '基础巩固', 3: '理解运用', 4: '分析综合', 5: '迁移表达'}
TUTOR_LEVEL = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3}   # 1识记 / 2理解 / 3应用
QTYPES = {'oral': '口头问答', 'choice': '口播选择', 'judge': '口头判断',
          'complete': '口头补全', 'action': '说做结合'}

UNIT = {
    'subject': '英语',
    'edition': '人教PEP 2012年版（三年级起点，2012年审查通过）',
    'grade': '三年级上册',
    'unit_no': 1,
    'title': 'Unit 1 Hello!',
    'theme': '问候、自我介绍、询问姓名、道别；学习用品词汇；26个字母',
    'textbook_pages': '2-11',
    'pdf_pages': '7-16',
    'source_pdf': r'C:\Users\Administrator\Desktop\义务教育教科书·英语（PEP）（三年级起点）三年级上册.pdf',
    'period_plan': '主流教案6课时：A talk / A learn / A sing / B talk / B learn / B read+check+Story time',
}

VOICE_RULES = [
    '题干即口播稿：所有 stem 可直接朗读，中文指令+英文内容，不依赖屏幕即可听懂作答。',
    '屏显仅辅助：screen_assist 为可选提示（单词卡/图片/课文页），不看也能答。',
    '答案可口述：无书写、连线、圈画类笔头任务；答案为单词/短句/字母/数字/中文。',
    '选择题选项已读进题干（A/B/C），说字母或选项内容均可判对。',
    '英文答案不收中文谐音；谐音作答判模糊，提示孩子用英文再说一遍。',
    '动作题（Let’s do）判分只看口述英文指令，动作为附加活动，可由家长或摄像头观察。',
    '开放题（oral/answer 含“开放”）需 AI 按答案要点评判，accept 仅作关键词兜底。',
]


def Q(diff, qtype, stem, answer, accept, explanation, hint, tag, fix,
      screen, voice_note=None, options=None):
    q = {'difficulty': diff, 'qtype': qtype, 'stem': stem, 'answer': answer,
         'accept': list(accept), 'explanation': explanation, 'hint': hint,
         'weak_tag': tag, 'remediation': fix, 'screen_assist': screen,
         'voice_note': voice_note or ''}
    if options:
        q['options'] = options
        # 只接受正确字母与正确选项内容，错误选项不得判对
        if q['answer'] not in q['accept']:
            q['accept'].append(q['answer'])
        correct_text = options[q['answer']]
        if correct_text not in q['accept']:
            q['accept'].append(correct_text)
    if qtype == 'judge':
        yes = ['对', '正确', '是的', 'true', 'yes']
        no = ['错', '不对', '错误', 'false', 'no']
        q['accept'] += (yes if answer in ('对', '正确') else no)
    return q


def M(name, knowledge, questions):
    return {'name': name, 'knowledge': knowledge, 'questions': questions}


LESSONS = [
    # ---------------- L01 A Let's talk ----------------
    {'lesson_no': 1, 'part': 'A', 'pages': '4',
     'title': 'A Let’s talk & Let’s play：问候与自我介绍',
     'aliases': ['A部分对话', '第一课时', 'Let’s talk', '打招呼', 'Hello', 'Hi', '自我介绍', "I'm"],
     'periods': [{'period_no': 1, 'title': '第1课时：问候与自我介绍', 'modules': [
        M('打招呼 Hello / Hi',
          ['Hello! / Hi! 用于见面打招呼，相当于“你好”。',
           'Hi 比 Hello 更随意，朋友之间常用。',
           '别人对你说 Hello/Hi，回应也用 Hello/Hi。',
           'Goodbye/Bye 是分别时说的，不能用来打招呼。'],
          [
            Q(1, 'oral', '跟我读一遍：Hello!', 'Hello', ['hello'],
              'Hello 是最常用的打招呼用语，意思是“你好”。', '听清楚，大声说：Hello!',
              '问候语跟读', '再听一遍录音，模仿语音语调跟读 Hello 三遍。',
              '屏显 Hello 单词卡与笑脸图（可不看）。', '语音转写应为 hello；说 hi 判模糊并肯定其也是问候语。'),
            Q(2, 'oral', '见到好朋友想打招呼，除了 Hello，还可以说哪个更随意的词？', 'Hi', ['hi'],
              'Hi 比 Hello 更随意，好朋友之间常说 Hi!', '想一想，比 Hello 短一点的那个词。',
              '问候语辨析', '对比读 Hello / Hi，说说分别什么时候用。',
              '屏显 Hello 与 Hi 两张单词卡（可不看）。'),
            Q(3, 'choice', '早上在校门口遇到同学，想打招呼应该说什么？A. Goodbye! B. Thank you! C. Hello!',
              'C', [], '见面打招呼用 Hello 或 Hi；Goodbye 是分别时说的，Thank you 是谢谢。',
              '打招呼是见面还是分别的时候？', '情景问候', '用 Hello / Hi / Goodbye 各说一个情景句。',
              '屏显校门口情景图（可不看，选项已口播）。', '说字母 C 或 Hello 都算对。',
              {'A': 'Goodbye!', 'B': 'Thank you!', 'C': 'Hello!'}),
            Q(4, 'judge', '判断对错：和好朋友分别的时候，我们说“Hello!”。', '错', [],
              '分别时要说 Goodbye 或 Bye，Hello 是见面打招呼用的。', '分别的时候挥挥手说什么？',
              '问候与道别混淆', '把 Hello / Goodbye 分别配到“见面”“分别”两个情景里说一说。',
              '屏显见面与分别两幅小图（可不看）。'),
            Q(5, 'oral', '现在假装我是你的新同学，我对你说“Hello!”，请你回应我，再用英文说说你的名字。',
              '开放：Hello/Hi + I’m …（名字）', ['hello', 'hi', "i'm", 'my name'],
              '示例：Hello! I’m Chen Jie. 先回应问候，再介绍自己。', '先说 Hello，再说 I’m 加你的名字。',
              '问候+自我介绍连用', '和家长玩“新朋友见面”游戏，完整说一轮。',
              '屏显对话气泡 Hello! → I’m …（可不看）。', '开放题：需听到问候语和 I’m/My name’s 自我介绍两个要点。'),
          ]),
        M('自我介绍 I’m …',
          ['I’m = I am，意思是“我是”。',
           'I’m + 名字，用来介绍自己：I’m Mike. / I’m Wu Binbin.',
           '也可以用 My name’s + 名字。',
           '课本人物：Mike、Wu Binbin、Chen Jie、Sarah、John、Liu Xin、Miss White（老师）、Zoom（熊）、Zip（松鼠）。'],
          [
            Q(1, 'oral', '跟我读一遍：I’m Mike.', "I'm Mike", ["i'm mike", 'im mike'],
              'I’m Mike 意思是“我是迈克”，I’m 是 I am 的缩写。', '注意 I’m 的发音，跟读一遍。',
              '自我介绍跟读', '跟读 I’m Mike / I’m Sarah 各两遍。',
              '屏显 Mike 头像与句子卡（可不看）。'),
            Q(2, 'complete', '口头补全句子：你叫陈杰，用英文说“我是陈杰”——I’m ___.', 'Chen Jie',
              ['chen jie', 'chenjie'], 'I’m 后面直接加名字：I’m Chen Jie.', 'I’m 后面说你的名字。',
              'I’m 句型', '用 I’m 说说自己和其他家人的名字。',
              '屏显句子卡 I’m ___.（可不看）。'),
            Q(3, 'oral', '你想告诉新朋友你叫吴斌斌，用英文完整怎么说？', "I'm Wu Binbin.",
              ["i'm wu binbin", 'im wu binbin', "my name's wu binbin", 'my names wu binbin'],
              '可以说 I’m Wu Binbin. 也可以说 My name’s Wu Binbin.', '用 I’m 开头试试。',
              '自我介绍表达', '把 I’m … 和 My name’s … 两种说法各说一遍。',
              '屏显 Wu Binbin 头像（可不看）。'),
            Q(4, 'choice', '听句子说意思：“Hi, I’m Sarah.” 是什么意思？A. 你好，我是萨拉。 B. 再见，萨拉。 C. 你叫什么名字？',
              'A', [], 'Hi 是你好，I’m Sarah 是我是萨拉，合起来是“你好，我是萨拉”。',
              'I’m 是“我是”还是“你是”？', '句子理解', '听 I’m … 句子说中文意思，练三句。',
              '屏显 Sarah 头像（可不看，选项已口播）。', '说字母 A 或“你好，我是萨拉”都算对。',
              {'A': '你好，我是萨拉。', 'B': '再见，萨拉。', 'C': '你叫什么名字？'}),
            Q(5, 'oral', '用英文完整介绍自己：先打招呼，再说自己的名字，最后问问对方的名字。',
              '开放：Hello! I’m …. What’s your name?', ['hello', 'hi', "i'm", "what's your name", 'whats your name'],
              '示例：Hello! I’m Li Ming. What’s your name? 三步：问候→介绍→询问。',
              '一步一步来：Hello → I’m … → What’s your name?', '完整交际',
              '和家长完整演一遍“认识新朋友”对话。', '屏显三步流程图（可不看）。',
              '开放题：问候、自我介绍、询问姓名三个要点齐全才算熟练。'),
          ]),
     ]}]},
    # ---------------- L02 A Let's learn ----------------
    {'lesson_no': 2, 'part': 'A', 'pages': '5',
     'title': 'A Let’s learn & Let’s chant：文具词汇（一）',
     'aliases': ['第二课时', '文具单词', 'ruler', 'pencil', 'eraser', 'crayon', 'I have', 'Let’s learn'],
     'periods': [{'period_no': 1, 'title': '第2课时：文具词汇与 I have 句型', 'modules': [
        M('文具词 ruler / pencil / eraser / crayon',
          ['ruler 尺子；pencil 铅笔；eraser 橡皮；crayon 蜡笔。',
           '四个词都要求听、说、认读。',
           'eraser 以元音音素开头，前面用 an：an eraser。'],
          [
            Q(1, 'oral', '听我说单词，说中文意思：ruler.', '尺子', ['尺子', '直尺'],
              'ruler 是尺子，用来画直线、量长度。', '想想文具盒里直直的、能量长度的东西。',
              '词义识记', '拿出实物尺子，边指边说 ruler 三遍。',
              '屏显尺子图片与单词卡（可不看）。'),
            Q(2, 'oral', '“铅笔”用英文怎么说？', 'pencil', ['pencil'],
              'pencil 是铅笔，写字画画用的。', '注意 pen 是钢笔，铅笔多一个音节。',
              '中英互译', 'pencil / pen 对比读，说说区别。',
              '屏显铅笔图片（可不看）。', '语音转写应为 pencil；说 pen 判模糊并提示区别。'),
            Q(3, 'choice', '我说一个词，选出它的中文意思：eraser. A. 蜡笔 B. 橡皮 C. 尺子',
              'B', [], 'eraser 是橡皮，擦铅笔字用的。', '写错字用什么擦？',
              '词义辨析', 'eraser / crayon 卡片配对游戏。',
              '屏显橡皮图片（可不看，选项已口播）。', '说字母 B 或“橡皮”都算对。',
              {'A': '蜡笔', 'B': '橡皮', 'C': '尺子'}),
            Q(4, 'oral', '我说中文你快速说英文，两个词：蜡笔、橡皮。', 'crayon, eraser',
              ['crayon', 'eraser'], '蜡笔是 crayon，橡皮是 eraser。', '蜡笔画画，橡皮擦字。',
              '词汇快速提取', '家长说中文孩子抢答英文，四个文具词轮流练。',
              '屏显四张文具单词卡（可不看）。', '两个词都说对才算熟练；只对一个判模糊。'),
            Q(5, 'oral', '打开你的文具盒，拿出一件文具，用英文说“我有一……”。',
              '开放：I have a pencil/ruler/crayon. 或 I have an eraser.',
              ['i have a', 'i have an'], '示例：I have a pencil. / I have an eraser. 注意 eraser 前用 an。',
              '用 I have 开头，后面加文具的英文。', '句型运用',
              '把文具盒里的东西逐件用 I have … 介绍。', '屏显 I have a/an … 句子卡（可不看）。',
              '开放题：I have 句型正确且文具词与实物一致；eraser 前用 an 是加分点。'),
          ]),
        M('I have a/an … 与 Me too!',
          ['I have a + 文具：I have a ruler. 我有一把尺子。',
           'I have an + 元音音素开头的词：I have an eraser.',
           'Me too! 意思是“我也是/我也有”，表示和别人一样。',
           'Let’s chant 节奏：I have a ruler. Me too!'],
          [
            Q(1, 'oral', '跟我读一遍：I have a ruler.', 'I have a ruler.', ['i have a ruler'],
              'I have a ruler 意思是“我有一把尺子”。', 'have 是“有”，跟读整句。',
              '句型跟读', '跟读 I have a ruler / I have a pencil 各两遍。',
              '屏显句子卡与尺子图（可不看）。'),
            Q(2, 'complete', '口头补全句子：我有一块橡皮——I have ___ eraser.', 'an', ['an'],
              'eraser 以元音音素开头，前面要用 an，不用 a。', '橡皮 eraser 开头是元音，用 a 还是 an？',
              'a/an 辨析', '对比说 a ruler / an eraser，体会区别。',
              '屏显 a / an 两张卡片（可不看）。'),
            Q(3, 'choice', '“我有一支蜡笔”英文怎么说？A. I have a crayon. B. I have an crayon. C. I have crayon.',
              'A', [], 'crayon 以辅音音素开头，用 a：I have a crayon.', '蜡笔 crayon 开头是辅音还是元音？',
              'a/an 运用', '把四个文具词分别放进 I have a/an … 说一遍。',
              '屏显三个选项句子卡（可不看，选项已口播）。', '说字母 A 或完整句子都算对。',
              {'A': 'I have a crayon.', 'B': 'I have an crayon.', 'C': 'I have crayon.'}),
            Q(4, 'oral', '我说“I have a pencil.”，你也有铅笔，用英文说“我也有！”', 'Me too!',
              ['me too'], 'Me too! 表示“我也是/我也有”，是歌谣里的固定回应。', '两个字，表示“我也是”。',
              '交际回应', '和家长玩 I have … / Me too! 接龙。',
              '屏显 Me too! 句子卡（可不看）。'),
            Q(5, 'oral', '用英文说两句话：你有一把尺子，我有一块橡皮。',
              'I have a ruler. I have an eraser.', ['i have a ruler', 'i have an eraser'],
              'I have a ruler. I have an eraser. 注意 ruler 前用 a，eraser 前用 an。',
              '先说尺子，再说橡皮，注意 a 和 an。', '句型综合',
              '换不同文具再编两组句子说一说。', '屏显两句示范（可不看）。',
              '两句齐全且 a/an 正确才算熟练。'),
          ]),
     ]}]},
    # ---------------- L03 A Let's sing ----------------
    {'lesson_no': 3, 'part': 'A', 'pages': '6',
     'title': 'A Let’s sing & Let’s find out：字母与字母歌',
     'aliases': ['第三课时', '字母', 'ABC song', '字母歌', 'Let’s sing', '26个字母'],
     'periods': [{'period_no': 1, 'title': '第3课时：26个字母与字母歌', 'modules': [
        M('26 个字母与 ABC song',
          ['英语字母表共 26 个字母，从 A 到 Z。',
           '每个字母有大写和小写两种形式，如 Aa、Bb、Cc。',
           '本单元 Let’s sing 学唱 ABC song（字母歌）。',
           'Let’s find out：在生活里找字母（如衣服尺码、标志）。'],
          [
            Q(1, 'oral', '英语字母表一共有多少个字母？', '26', ['26', '二十六'],
              '英语字母表一共 26 个字母，从 A 到 Z。', '跟着字母歌数一数。',
              '字母常识', '唱一遍字母歌，边唱边数。',
              '屏显 26 个字母表（可不看）。'),
            Q(2, 'oral', '本单元学的字母歌，英文名字叫什么？', 'ABC song', ['abc song', 'abc'],
              '字母歌叫 ABC song，唱的就是 26 个字母。', '歌名就是开头三个字母加 song。',
              '字母歌', '完整唱一遍 ABC song。',
              '屏显 ABC song 歌名卡（可不看）。'),
            Q(3, 'complete', '按顺序接着说：A B C D E F ___', 'G', ['g'],
              '字母顺序 A B C D E F G，F 后面是 G。', '唱字母歌，F 后面唱什么？',
              '字母顺序', '从 A 说到 G，再从 G 倒着说回 A。',
              '屏显字母条 A–G（可不看）。', '语音转写应为 g；说中文“居”判模糊并提示说字母。'),
            Q(4, 'choice', '小写字母 b 对应的大写字母是哪个？A. D B. B C. P',
              'B', [], 'b 的大写是 B。注意 b 和 d、p 形状容易混。', 'b 的大写和它长得像不像？',
              '大小写配对', '把 b d p q 四个易混字母的大写小写配一配、读一读。',
              '屏显 b/d/p 字母卡（可不看，选项已口播）。', '说字母 B 或“大写B”都算对。',
              {'A': 'D', 'B': 'B', 'C': 'P'}),
            Q(5, 'oral', '从 A 开始，按顺序说出前 10 个字母。', 'A B C D E F G H I J',
              ['abcdefghij', 'a b c d e f g h i j'], '前 10 个字母：A B C D E F G H I J。',
              '慢慢来，跟着字母歌的调子说。', '字母顺序输出',
              '计时挑战：10 秒内说完前 10 个字母。', '屏显字母表前 10 个（可不看）。',
              '顺序正确且 10 个齐全才算熟练；漏一个判模糊。'),
          ]),
     ]}]},
    # ---------------- L04 B Let's talk ----------------
    {'lesson_no': 4, 'part': 'B', 'pages': '7',
     'title': 'B Let’s talk & Let’s play：询问姓名与道别',
     'aliases': ['第四课时', 'B部分对话', 'What’s your name', '询问姓名', 'Goodbye', 'Bye', '道别'],
     'periods': [{'period_no': 1, 'title': '第4课时：询问姓名与道别', 'modules': [
        M('询问姓名 What’s your name?',
          ['What’s your name? 意思是“你叫什么名字？”。',
           '回答：My name’s + 名字，或 I’m + 名字。',
           '对话示例：—What’s your name? —My name’s John.',
           'your 意思是“你（们）的”，只要求听、说。'],
          [
            Q(1, 'oral', '跟我读一遍：What’s your name?', "What's your name?",
              ["what's your name", 'whats your name'], 'What’s your name? 是问对方名字的常用句。',
              '注意 what’s 和 your 的发音，跟读整句。', '问句跟读',
              '跟读三遍，再对着玩具娃娃问一问。', '屏显句子卡（可不看）。'),
            Q(2, 'oral', '“What’s your name?”是什么意思？', '你叫什么名字',
              ['你叫什么名字', '你的名字是什么', '你叫什么'], '这句话用来询问对方的名字。',
              'name 是名字，your 是你的。', '句义理解', '听句子说中文，练 What’s your name / I’m … 两句。',
              '屏显中文句卡（可不看）。'),
            Q(3, 'complete', '我问你答：What’s your name? 你叫 Lily，用英文回答——My name’s ___.',
              'Lily', ['lily', "i'm lily", 'im lily'], '回答 My name’s Lily. 或 I’m Lily. 都可以。',
              'My name’s 后面说名字。', '问答配对', '和家长互换角色问答三遍。',
              '屏显 Lily 头像与答句卡（可不看）。'),
            Q(4, 'choice', '别人问“What’s your name?”，合适的回答是？A. Goodbye! B. I have a pen. C. My name’s John.',
              'C', [], '问名字就答名字：My name’s John. Goodbye 是道别，I have a pen 是说有钢笔。',
              '问什么答什么，名字怎么答？', '情景应答', '把问句和三个答句配一配，说说为什么。',
              '屏显三个答句卡（可不看，选项已口播）。', '说字母 C 或完整答句都算对。',
              {'A': 'Goodbye!', 'B': 'I have a pen.', 'C': 'My name’s John.'}),
            Q(5, 'oral', '完整对话：我先问“What’s your name?”，你回答自己的名字，再反过来问我。',
              '开放：My name’s …. What’s your name? / And you?',
              ['my name', "i'm", "what's your name", 'whats your name', 'and you'],
              '示例：My name’s Chen Jie. What’s your name? 先答再问，交际才完整。',
              '答完名字，别忘了把问题抛回来。', '双向交际',
              '和家长完整演一轮互相认识。', '屏显对话流程图（可不看）。',
              '开放题：回答名字+反问对方两个要点齐全才算熟练。'),
          ]),
        M('道别 Goodbye / Bye',
          ['Goodbye! / Bye! 用于分别，意思是“再见”。',
           'Bye 更短更随意，可以说 Bye, Miss White!',
           'Miss White 是老师；称呼放在道别语后面。'],
          [
            Q(1, 'oral', '跟我读一遍：Goodbye!', 'Goodbye', ['goodbye'],
              'Goodbye 是“再见”，分别时说。', 'good 加 bye，跟读一遍。',
              '道别语跟读', '跟读 Goodbye / Bye 各两遍。', '屏显 Goodbye 单词卡（可不看）。'),
            Q(2, 'oral', '放学和老师说再见，除了 Goodbye，还可以说哪个更短的词？', 'Bye',
              ['bye', 'bye-bye', 'byebye'], 'Bye 更短更随意，Bye, Miss White! 就是和怀特老师说再见。',
              '比 Goodbye 短，bye 开头。', '道别语辨析', 'Goodbye / Bye 各配一个情景说一说。',
              '屏显 Bye 单词卡（可不看）。'),
            Q(3, 'choice', '放学离开学校时应该说什么？A. Hello! B. Goodbye! C. What’s your name?',
              'B', [], '离开时道别说 Goodbye 或 Bye；Hello 是见面打招呼。', '离开学校是见面还是分别？',
              '情景道别', '把 Hello / Goodbye / What’s your name 配到正确情景。',
              '屏显放学情景图（可不看，选项已口播）。', '说字母 B 或 Goodbye 都算对。',
              {'A': 'Hello!', 'B': 'Goodbye!', 'C': 'What’s your name?'}),
            Q(4, 'judge', '判断对错：Miss White 是老师，和她说再见可以说“Bye, Miss White!”', '对', [],
              'Bye, Miss White! 是教材里的原句，道别语+称呼，正确。', '教材里 Zoom 他们就是这么说的。',
              '道别语运用', '用 Bye, … 和不同人物（妈妈/老师/同学）道别说一说。',
              '屏显 Miss White 头像（可不看）。'),
            Q(5, 'oral', '情景表演：放学了，先跟老师说再见，再跟同学说再见，用英文说两句。',
              '开放：Goodbye, Miss White! Bye!', ['goodbye', 'bye'],
              '示例：Goodbye, Miss White! Bye, Wu Binbin! 两句道别，称呼可换。',
              '一句给老师，一句给同学。', '连续交际', '演一演放学道别，加上挥手动作。',
              '屏显放学情景图（可不看）。', '开放题：两句道别语齐全、对象清楚才算熟练。'),
          ]),
     ]}]},
    # ---------------- L05 B Let's learn ----------------
    {'lesson_no': 5, 'part': 'B', 'pages': '8',
     'title': 'B Let’s learn & Let’s do：文具词汇（二）与课堂指令',
     'aliases': ['第五课时', 'bag', 'pen', 'pencil box', 'book', 'Let’s do', '课堂指令', 'Open your book'],
     'periods': [{'period_no': 1, 'title': '第5课时：文具词汇与听做指令', 'modules': [
        M('文具词 bag / pen / pencil box / book',
          ['bag 包；pen 钢笔；pencil box 铅笔盒；book 书。',
           '加上 A 部分的 ruler / pencil / eraser / crayon，共 8 个文具词，都要求听、说、认读。',
           'pencil box 是两个词合起来的复合词。'],
          [
            Q(1, 'oral', '听我说单词，说中文意思：book.', '书', ['书', '书本'],
              'book 是书，open your book 就是打开你的书。', '课堂上天天都要打开它。',
              '词义识记', '拿起书边指边说 book 三遍。', '屏显书本图片（可不看）。'),
            Q(2, 'oral', '“钢笔”用英文怎么说？', 'pen', ['pen'],
              'pen 是钢笔。注意和铅笔 pencil 区分。', '比 pencil 短的那个词。',
              '中英互译', 'pen / pencil 对比读并说中文。', '屏显钢笔图片（可不看）。',
              '说 pencil 判模糊并提示：pencil 是铅笔。'),
            Q(3, 'choice', 'pencil box 是什么意思？A. 铅笔盒 B. 书包 C. 蜡笔',
              'A', [], 'pencil 是铅笔，box 是盒子，pencil box 就是铅笔盒。',
              'pencil 加 box，装铅笔的盒子。', '复合词理解', '说说 pencil box 里能装哪些文具（用英文）。',
              '屏显铅笔盒图片（可不看，选项已口播）。', '说字母 A 或“铅笔盒”都算对。',
              {'A': '铅笔盒', 'B': '书包', 'C': '蜡笔'}),
            Q(4, 'oral', '我说中文你快速说英文，两个词：书包、书。', 'bag, book', ['bag', 'book'],
              '书包是 bag，书是 book。', '背在肩上的是 bag，捧在手里的是 book。',
              '词汇快速提取', '8 个文具词中英抢答游戏。', '屏显单词卡（可不看）。',
              '两个词都说对才算熟练；只对一个判模糊。'),
            Q(5, 'oral', '用英文说说你的书包里有什么，至少说出两样文具。',
              '开放：I have a book. I have a pen. 等', ['i have a', 'i have an'],
              '示例：I have a book. I have a pencil box. 用 I have … 连说两样。',
              '用 I have 开头，一样一样说。', '真实表达',
              '整理书包，边拿边用英文介绍。', '屏显书包透视图（可不看）。',
              '开放题：两样文具词正确、句型正确才算熟练。'),
          ]),
        M('课堂指令 Open / Show / Close / Carry',
          ['Open your pencil box. 打开你的铅笔盒。',
           'Show me your pen. 给我看看你的钢笔。',
           'Close your book. 合上你的书。',
           'Carry your bag. 背上你的包。',
           'Let’s do：听指令做动作；no 和 your 只要求听、说。'],
          [
            Q(1, 'oral', '听指令说中文意思：Open your book.', '打开你的书',
              ['打开你的书', '打开书'], 'Open 是打开，Open your book 就是打开你的书。',
              'open 是开还是关？', '指令理解', '听 Open / Close 指令说中文并做动作。',
              '屏显打开的书图片（可不看）。'),
            Q(2, 'oral', '“合上你的书”用英文怎么说？', 'Close your book.', ['close your book'],
              'Close 是合上、关上，Close your book 是合上你的书。', '合上 close，和 open 相反。',
              '指令表达', 'Open / Close your book 边说边做。', '屏显合上的书图片（可不看）。'),
            Q(3, 'choice', '我说“Show me your pen.”，你应该做什么？A. 背上书包 B. 打开铅笔盒 C. 给我看你的钢笔',
              'C', [], 'Show me … 是“给我看看……”，Show me your pen 就是把钢笔给我看。',
              'show 是展示、给别人看。', '指令辨析', '四个指令连起来听做一遍。',
              '屏显三幅动作图（可不看，选项已口播）。', '说字母 C 或“给我看你的钢笔”都算对。',
              {'A': '背上书包', 'B': '打开铅笔盒', 'C': '给我看你的钢笔'}),
            Q(4, 'action', '我说中文，你说英文指令并做动作：“打开你的铅笔盒”。',
              'Open your pencil box.', ['open your pencil box'],
              'Open your pencil box. 打开你的铅笔盒。说对指令并做出动作。',
              '打开 open，铅笔盒 pencil box。', '说做结合',
              '四个指令各说一遍并做动作，家长检查。', '屏显铅笔盒图片（可不看）。',
              '判分只看口述英文指令；动作由家长或摄像头观察，作为附加反馈。'),
            Q(5, 'oral', '你来当小老师：用英文发出两个课堂指令，让家长或机器人做动作。',
              '开放：Open your book. Show me your pen. 等',
              ['open your', 'show me your', 'close your', 'carry your'],
              '示例：Open your book. Close your book. 指令说清楚，对方才能做对。',
              '从 Open / Show / Close / Carry 里挑两个。', '指令输出',
              '当小老师发令，家长做动作，互换角色。', '屏显四个指令卡（可不看）。',
              '开放题：两个指令结构正确（动词+your/me+文具）才算熟练。'),
          ]),
     ]}]},
    # ---------------- L06 Start to read / Let's check / Story time ----------------
    {'lesson_no': 6, 'part': 'B+C', 'pages': '9-11',
     'title': 'B Start to read · Let’s check · C Story time：认读检测与故事',
     'aliases': ['第六课时', 'Start to read', 'Let’s check', 'Story time', '故事', 'Zoom', 'Zip', '认读'],
     'periods': [{'period_no': 1, 'title': '第6课时：认读检测与故事时间', 'modules': [
        M('单词认读与检测任务',
          ['Start to read：Read and count 数单词出现次数；Circle the same letters 找相同字母。',
           'Let’s check：Look and match 看图配对；Listen and number 听音标序号。',
           '8 个文具词要能听、说、认读；注意单词的首字母。'],
          [
            Q(1, 'oral', '单词 pen 的第一个字母是什么？', 'p', ['p'],
              'pen 以字母 p 开头。', '拼一拼：p-e-n。', '首字母',
              '说说 pencil / bag / book 的首字母。', '屏显 pen 单词卡（可不看）。',
              '语音转写应为字母 p；说中文“匹”判模糊并提示说字母。'),
            Q(2, 'oral', '我说单词，你按顺序说出它的前两个字母：book.', 'b, o', ['bo', 'b o'],
              'book 拼作 b-o-o-k，前两个字母是 b 和 o。', '慢慢拼：b…o…o…k。',
              '字母辨认', '口头拼读 bag / pen / book 三个词。', '屏显 book 单词卡（可不看）。',
              '字母连读转写可能为 bo，算对。'),
            Q(3, 'choice', '哪个单词以字母 p 开头？A. bag B. pen C. book',
              'B', [], 'pen 以 p 开头；bag 以 b 开头，book 也以 b 开头。', '拼一拼每个词的开头。',
              '首字母辨析', '把 8 个文具词按首字母 b / p / r / e / c 分类说一说。',
              '屏显三个单词卡（可不看，选项已口播）。', '说字母 B 或 pen 都算对。',
              {'A': 'bag', 'B': 'pen', 'C': 'book'}),
            Q(4, 'oral', 'Let’s check 里的“Listen and number”是要我们做什么？用中文说。',
              '听录音给图片标序号', ['听录音标序号', '听音标号', '听录音给图片编号', '听录音编号'],
              'Listen 是听，number 是编号：听录音，按顺序给图片标序号。',
              'listen 听，number 号码。', '检测任务理解', '说说 Look and match 又是做什么（看图配对）。',
              '屏显检测页截图（可不看）。', '开放要点：听到“听录音/听音”和“标号/编号/排序”即算对。'),
            Q(5, 'oral', '把 8 个文具词分分类：哪些是“用来写字画画的笔”？用英文说出来。',
              'pencil, pen, crayon', ['pencil', 'pen', 'crayon'],
              'pencil 铅笔、pen 钢笔、crayon 蜡笔是笔；ruler 尺子、eraser 橡皮、bag 包、pencil box 铅笔盒、book 书不是。',
              '想一想，哪些能写出字、画出画？', '词汇分类',
              '再按“装东西的”和“不是装东西的”分一次类。', '屏显 8 张单词卡（可不看）。',
              '三个笔类词齐全才算熟练；少一个判模糊。'),
          ]),
        M('Story time：Zoom 和 Zip',
          ['故事人物：Zoom（熊）、Zip（松鼠）、Tutu（被猜到的名字）。',
           '关键句：Who’s there? 谁在那儿？/ Are you Tutu? 你是图图吗？/ No! 不是！/ Guess! 猜猜看！/ I’m Zip! 我是 Zip！',
           'Let’s play! 我们一起玩吧！/ Great! 太好了！',
           '故事用上了本单元的问候、自我介绍和询问句型。'],
          [
            Q(1, 'oral', '故事里和 Zoom 说话的小松鼠叫什么名字？', 'Zip', ['zip'],
              '小松鼠叫 Zip，大熊叫 Zoom。', '名字和 Zoom 一样是 Z 开头。',
              '故事人物', '说说 Zoom 和 Zip 分别是什么动物。', '屏显 Zip 与 Zoom 头像（可不看）。'),
            Q(2, 'oral', '故事里“Who’s there?”是什么意思？', '谁在那儿',
              ['谁在那儿', '谁在那里', '是谁在那', '是谁'], 'Who’s there? 是问“谁在那儿？”，听到声音不知道是谁时用。',
              'who 是谁，there 是那儿。', '故事句理解', '用 Who’s there? 和家长玩敲门猜人游戏。',
              '屏显故事第一幅图（可不看）。'),
            Q(3, 'choice', 'Zoom 问“Are you Tutu?”，对方怎么回答？A. No! B. Great! C. OK!',
              'A', [], '对方说 No! 不是，然后让 Zoom 猜 Guess!，最后揭晓 I’m Zip!',
              '对方不是 Tutu，先说“不是”。', '故事细节', '按顺序说说故事里猜名字的过程。',
              '屏显故事对话图（可不看，选项已口播）。', '说字母 A 或 No 都算对。',
              {'A': 'No!', 'B': 'Great!', 'C': 'OK!'}),
            Q(4, 'oral', '故事里知道是 Zip 后大家都很开心，“太好了/好极了”用的是故事里哪个词？',
              'Great', ['great'], 'Great! 表示“太好了”，提议一起玩时说 Let’s play!，回应可以用 Great!',
              'G 开头，表示特别棒。', '故事语言', '用 Great! 回应别人的好提议，练两组对话。',
              '屏显 Great! 句子卡（可不看）。'),
            Q(5, 'oral', '演一演这个故事：你当 Zoom，先问“谁在那儿”，再猜对方是不是 Tutu，用英文说两句。',
              "Who's there? Are you Tutu?", ["who's there", 'whos there', 'are you tutu'],
              "Who’s there? Are you Tutu? 先问再猜，就是故事里 Zoom 的做法。",
              '第一句 who 开头，第二句 Are you 开头。', '故事表演',
              '和家长分角色演完整故事，加上表情动作。', '屏显故事四幅图（可不看）。',
              '两句齐全、顺序正确才算熟练。'),
          ]),
     ]}]},
]


def build():
    lessons = json.loads(json.dumps(LESSONS, ensure_ascii=False))
    seen = set()
    nq = nm = np_ = 0
    for l in lessons:
        l['id'] = 'EN-G3S-U1-L%02d' % l['lesson_no']
        for p in l['periods']:
            np_ += 1
            p['id'] = '%s-P%d' % (l['id'], p['period_no'])
            for mi, m in enumerate(p['modules'], 1):
                nm += 1
                m['module_no'] = mi
                m['id'] = '%s-M%d' % (p['id'], mi)
                qs = m['questions']
                assert len(qs) == 5, '%s 题目数=%d' % (m['id'], len(qs))
                assert [q['difficulty'] for q in qs] == [1, 2, 3, 4, 5], m['id']
                for qi, q in enumerate(qs, 1):
                    nq += 1
                    q['id'] = '%s-Q%d' % (m['id'], qi)
                    assert q['id'] not in seen
                    seen.add(q['id'])
                    q['tutor_level'] = TUTOR_LEVEL[q['difficulty']]
                    q['difficulty_label'] = DIFF_LABELS[q['difficulty']]
                    assert q['qtype'] in QTYPES
                    # 语音可用性硬校验
                    for bad in ('看图', '看屏幕', '写一写', '连一连', '圈一圈', '圈出', '抄写', '描红'):
                        assert bad not in q['stem'], '%s 含笔头/看屏措辞: %s' % (q['id'], bad)
                    if q.get('options'):
                        assert q['answer'] in q['options'], q['id']
                        for k, v in q['options'].items():
                            assert v in q['stem'], '%s 选项 %s 未口播进题干' % (q['id'], k)
                            if k != q['answer']:
                                assert k not in q['accept'] and v not in q['accept'], \
                                    '%s 错误选项 %s 混入 accept' % (q['id'], k)
                    assert q['accept'], q['id']
                    for a in q['accept']:
                        assert ',' not in a, '%s accept 含英文逗号: %s' % (q['id'], a)
    stats = {'lessons': len(lessons), 'periods': np_, 'modules': nm, 'questions': nq}
    data = {
        'schema_version': '1.1-voice',
        'meta': {
            'difficulty_labels': DIFF_LABELS,
            'tutor_level_map': TUTOR_LEVEL,
            'question_types': QTYPES,
            'voice_mode': '语音为主、屏显辅助',
            'voice_rules': VOICE_RULES,
            'usage': {
                'lookup': '家长输入课/课时 → 按 lesson_no+period_no 或 aliases 定位模块；SQLite 查 v_review 视图。',
                'difficulty': '每模块 5 题难度 1→5；tutor_level 映射现有引擎 1识记/2理解/3应用。',
                'grading': '客观题用 accept 归一化匹配（大小写/空格/标点不敏感）；开放题 AI 按 answer 要点评判。',
                'voice': '直接朗读 stem；choice 选项已口播；screen_assist 仅作屏显辅助；voice_note 为语音判分提示。',
                'mastery': '答对 good 升间隔，模糊 fuzzy 降间隔，错误 weak 归零，艾宾浩斯 [0,1,2,4,7,15,30] 天。',
                'weak_loop': 'weak_tag 标记薄弱点 → remediation 巩固建议 → 同模块低难度题重练。',
                'tutor_bridge': 'import_to_tutor.py --json yingyu_pep_g3s_unit1.json --subject 英语 --prefix 三上英语U1·',
            },
        },
        'unit': dict(UNIT, stats=stats, lessons=lessons),
    }
    return data


def write_json(data):
    with open(JSON_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def write_db(data):
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.executescript('''
    CREATE TABLE unit (
        id TEXT PRIMARY KEY, subject TEXT, edition TEXT, grade TEXT,
        unit_no INTEGER, title TEXT, theme TEXT, textbook_pages TEXT, pdf_pages TEXT);
    CREATE TABLE lesson (
        id TEXT PRIMARY KEY, unit_id TEXT, lesson_no INTEGER, part TEXT,
        title TEXT, aliases TEXT, pages TEXT);
    CREATE TABLE period (
        id TEXT PRIMARY KEY, lesson_id TEXT, period_no INTEGER, title TEXT);
    CREATE TABLE module (
        id TEXT PRIMARY KEY, period_id TEXT, module_no INTEGER,
        name TEXT, knowledge TEXT);
    CREATE TABLE question (
        id TEXT PRIMARY KEY, module_id TEXT, difficulty INTEGER, tutor_level INTEGER,
        qtype TEXT, stem TEXT, options_json TEXT, answer TEXT, accept_json TEXT,
        explanation TEXT, hint TEXT, weak_tag TEXT, remediation TEXT,
        screen_assist TEXT, voice_note TEXT);
    CREATE INDEX idx_lesson_no ON lesson(unit_id, lesson_no);
    CREATE INDEX idx_q_module ON question(module_id);
    CREATE INDEX idx_q_diff ON question(difficulty);
    CREATE VIEW v_review AS
    SELECT u.unit_no, l.lesson_no, l.title AS lesson_title, l.aliases,
           p.period_no, m.module_no, m.name AS module_name, m.knowledge,
           q.id AS qid, q.difficulty, q.tutor_level, q.qtype, q.stem,
           q.options_json, q.answer, q.accept_json, q.explanation, q.hint,
           q.weak_tag, q.remediation, q.screen_assist, q.voice_note
    FROM question q
    JOIN module m ON m.id = q.module_id
    JOIN period p ON p.id = m.period_id
    JOIN lesson l ON l.id = p.lesson_id
    JOIN unit u ON u.id = l.unit_id;
    ''')
    u = data['unit']
    c.execute('INSERT INTO unit VALUES (?,?,?,?,?,?,?,?,?)',
              ('EN-G3S-U1', u['subject'], u['edition'], u['grade'], u['unit_no'],
               u['title'], u['theme'], u['textbook_pages'], u['pdf_pages']))
    for l in u['lessons']:
        c.execute('INSERT INTO lesson VALUES (?,?,?,?,?,?,?)',
                  (l['id'], 'EN-G3S-U1', l['lesson_no'], l['part'], l['title'],
                   json.dumps(l['aliases'], ensure_ascii=False), l['pages']))
        for p in l['periods']:
            c.execute('INSERT INTO period VALUES (?,?,?,?)',
                      (p['id'], l['id'], p['period_no'], p['title']))
            for m in p['modules']:
                c.execute('INSERT INTO module VALUES (?,?,?,?,?)',
                          (m['id'], p['id'], m['module_no'], m['name'],
                           json.dumps(m['knowledge'], ensure_ascii=False)))
                for q in m['questions']:
                    c.execute('INSERT INTO question VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                              (q['id'], m['id'], q['difficulty'], q['tutor_level'], q['qtype'],
                               q['stem'], json.dumps(q.get('options', {}), ensure_ascii=False),
                               q['answer'], json.dumps(q['accept'], ensure_ascii=False),
                               q['explanation'], q['hint'], q['weak_tag'], q['remediation'],
                               q['screen_assist'], q['voice_note']))
    conn.commit()
    conn.close()


def write_md(data):
    u = data['unit']
    lines = []
    ap = lines.append
    ap('# 英语（人教PEP 2012年版）三年级上册 第一单元知识模块与题库')
    ap('')
    ap('> 版本：%s ｜ 单元：%s ｜ 教材页码：%s（PDF 第 %s 页）' %
       (u['edition'], u['title'], u['textbook_pages'], u['pdf_pages']))
    ap('> 拆分口径：%s' % u['period_plan'])
    ap('> 规模：%d 课 / %d 课时 / %d 个知识模块 / %d 题（每模块 5 题，难度 1→5）' %
       (u['stats']['lessons'], u['stats']['periods'], u['stats']['modules'], u['stats']['questions']))
    ap('')
    ap('## 语音优先设计（语音为主、屏显辅助）')
    ap('')
    for r in VOICE_RULES:
        ap('- ' + r)
    ap('')
    ap('## 单元概览')
    ap('')
    ap('| 课 | 板块 | 课时 | 知识模块 | 教材页 |')
    ap('|---|---|---|---|---|')
    for l in u['lessons']:
        mods = '、'.join(m['name'] for p in l['periods'] for m in p['modules'])
        ap('| L%02d %s | %s | 第%d课时 | %s | %s |' %
           (l['lesson_no'], l['title'], l['part'], l['periods'][0]['period_no'], mods, l['pages']))
    ap('')
    ap('难度标签：1 识记入门 / 2 基础巩固 / 3 理解运用 / 4 分析综合 / 5 迁移表达；'
       'tutor_level 映射：1→识记、2→识记、3→理解、4→理解、5→应用。')
    ap('')
    for l in u['lessons']:
        ap('## L%02d %s' % (l['lesson_no'], l['title']))
        ap('')
        ap('别名检索：%s' % '、'.join(l['aliases']))
        for p in l['periods']:
            for m in p['modules']:
                ap('')
                ap('### %s %s' % (m['id'], m['name']))
                ap('')
                ap('**知识点**')
                for k in m['knowledge']:
                    ap('- ' + k)
                ap('')
                for q in m['questions']:
                    ap('**%s**（难度%d %s ｜ %s ｜ tutor_level %d）' %
                       (q['id'], q['difficulty'], q['difficulty_label'],
                        QTYPES[q['qtype']], q['tutor_level']))
                    ap('')
                    ap('- 题干（口播稿）：%s' % q['stem'])
                    ap('- 答案：%s' % q['answer'])
                    ap('- 可接受答案：%s' % '、'.join(q['accept']))
                    ap('- 讲解：%s' % q['explanation'])
                    ap('- 提示：%s' % q['hint'])
                    ap('- 薄弱点标签：%s ｜ 巩固建议：%s' % (q['weak_tag'], q['remediation']))
                    ap('- 屏显辅助：%s' % q['screen_assist'])
                    if q['voice_note']:
                        ap('- 语音判分提示：%s' % q['voice_note'])
                    ap('')
    with open(MD_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    data = build()
    write_json(data)
    write_db(data)
    write_md(data)
    s = data['unit']['stats']
    print('生成完成：%d课 / %d课时 / %d模块 / %d题' %
          (s['lessons'], s['periods'], s['modules'], s['questions']))
    print('JSON:', JSON_PATH)
    print('DB  :', DB_PATH)
    print('MD  :', MD_PATH)