# -*- coding: utf-8 -*-
"""
人教版数学三年级上册（2022年第2版）第一单元 时、分、秒 知识模块与题库
单一数据源 → 生成 JSON（AI查阅）+ SQLite（机器人查询）+ Markdown（人工审阅）

语音优先设计（语音为主、屏显辅助）：
1. 题干即口播稿：钟面/图表信息全部用语言描述进题干（如“分针从12走到3”），不看图也能答。
2. 数学符号口语化：题干用“减”“等于”“大于/小于/等于”；答案 accept 含符号与中文读法。
3. 时刻答案多格式：9:50 / 9点50 / 9时50分 均可（引擎归一化去冒号）。
4. 答案可口述：无列竖式书写、填空书写、连线、圈画类笔头任务；口头说结果与思路。
5. 选择题选项已读进题干（A/B/C），说字母或内容均可判对；错误选项不得判对。
6. 屏显仅辅助：screen_assist 为可选的钟面图/时间表截图，不承载作答必需信息。
7. 开放题（answer 含“开放”）需 AI 按答案要点评判，accept 仅作关键词兜底。

用法：python build_unit1_math.py
"""
import io
import json
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
JSON_PATH = os.path.join(HERE, 'shuxue_rj_g3s_unit1.json')
DB_PATH = os.path.join(HERE, 'shuxue_rj_g3s_unit1.db')
MD_PATH = os.path.join(HERE, '数学第一单元知识模块与题库.md')

DIFF_LABELS = {1: '识记入门', 2: '基础巩固', 3: '理解运用', 4: '分析综合', 5: '迁移表达'}
TUTOR_LEVEL = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3}
QTYPES = {'oral': '口头问答', 'choice': '口播选择', 'judge': '口头判断',
          'complete': '口头补全', 'action': '说做结合'}

UNIT = {
    'subject': '数学',
    'edition': '人教版 2022年8月第2版（2022年7月编者话）',
    'grade': '三年级上册',
    'unit_no': 1,
    'title': '时、分、秒',
    'theme': '认识秒；1时=60分、1分=60秒；时间单位换算；计算经过时间；时间单位选择与大小比较',
    'textbook_pages': '2-8',
    'pdf_pages': '7-13',
    'source_pdf': r'C:\Users\Administrator\Desktop\义务教育教科书 · 数学三年级上册 (1).pdf',
    'period_plan': '主流教案4课时：秒的认识 / 时间单位换算 / 经过时间的计算 / 练习一综合',
}

VOICE_RULES = [
    '题干即口播稿：钟面与图表信息用语言完整描述，不看屏幕即可听懂作答。',
    '数学符号口语化：题干用“减/等于/大于/小于”，答案 accept 含符号与中文读法。',
    '时刻答案多格式接受：9:50、9点50、9时50分 均可（归一化去冒号）。',
    '答案可口述：无列竖式、书写填空、连线、圈画类笔头任务。',
    '选择题选项已读进题干，说字母或内容均可判对；错误选项不判对。',
    '屏显仅辅助：screen_assist 为可选钟面图/时间表截图，标注“可不看”。',
    '开放题需 AI 按答案要点评判；估测体验类题看要点与理由，不苛求唯一答案。',
]


def Q(diff, qtype, stem, answer, accept, explanation, hint, tag, fix,
      screen, voice_note=None, options=None):
    q = {'difficulty': diff, 'qtype': qtype, 'stem': stem, 'answer': answer,
         'accept': list(accept), 'explanation': explanation, 'hint': hint,
         'weak_tag': tag, 'remediation': fix, 'screen_assist': screen,
         'voice_note': voice_note or ''}
    if options:
        q['options'] = options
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
    # ---------------- L01 秒的认识 ----------------
    {'lesson_no': 1, 'part': '新授', 'pages': '2-3',
     'title': '秒的认识',
     'aliases': ['第一课时', '秒的认识', '秒针', '1分=60秒', '钟面'],
     'periods': [{'period_no': 1, 'title': '第1课时：秒的认识', 'modules': [
        M('钟面上的针与大格小格',
          ['钟面上有12个数字、12个大格、60个小格。',
           '时针最短最粗，分针较长，秒针最长最细。',
           '分针走1小格是1分钟，走1大格是5分钟。',
           '秒针走1小格是1秒，走1大格是5秒。'],
          [
            Q(1, 'oral', '钟面上最长最细的那根针叫什么针？', '秒针', ['秒针'],
              '秒针最长最细，走得最快，用来计量秒。', '想想走得最快的那根针。',
              '钟面三针', '指着钟表说说时针、分针、秒针各是什么样。',
              '屏显钟面图（可不看）。'),
            Q(2, 'oral', '钟面上一共有多少个大格？', '12', ['12', '十二'],
              '钟面有12个数字，分成12个大格，每个大格里有5个小格。', '数一数钟面上的数字。',
              '钟面结构', '数出12个大格、60个小格。', '屏显钟面图（可不看）。'),
            Q(3, 'oral', '分针从数字12走到数字3，走了几个大格？是几分钟？', '3个大格，15分钟',
              ['15', '十五', '15分钟', '十五分钟', '3个大格'],
              '走了3个大格，每个大格5分钟，3乘5等于15分钟。', '每个大格是5分钟。',
              '分针大格', '分针从12走到6、走到9各是几分钟，说一说。',
              '屏显钟面分针走动图（可不看，走动已口述）。', '说出15分钟即算对，大格数作加分要点。'),
            Q(4, 'choice', '秒针从数字12走到数字6，经过了几秒？A. 6秒 B. 30秒 C. 60秒',
              'B', [], '走了6个大格，每大格5秒，6乘5等于30秒。不能按数字读成6秒。',
              '秒针走1大格是5秒，不是1秒。', '秒针大格易错', '对比说秒针走1大格5秒、走1小格1秒。',
              '屏显钟面图（可不看，选项已口播）。', '说字母B或30秒都算对。',
              {'A': '6秒', 'B': '30秒', 'C': '60秒'}),
            Q(5, 'oral', '用自己的话说说时针、分针、秒针有什么不同，谁走得最快。',
              '开放：秒针最长最细走得最快；时针最短最粗走得最慢', ['秒针', '最快', '时针', '最慢'],
              '秒针最长最细走得最快，时针最短最粗走得最慢，分针在中间。',
              '从长短粗细和快慢两方面说。', '三针比较', '拨动钟表模型，观察三针快慢。',
              '屏显三针对比图（可不看）。', '开放题：说出秒针最快、时针最慢两个要点。'),
          ]),
        M('认识秒',
          ['计量很短的时间，常用秒；秒是比分更小的时间单位。',
           '秒针走1小格的时间是1秒；钟表滴答一声大约是1秒。',
           '秒表一般在体育运动中用来记录以秒为单位的时间。',
           '有的电子表可以显示到秒，如6时55分57秒。'],
          [
            Q(1, 'oral', '比分更小的时间单位是什么？', '秒', ['秒'],
              '秒是比分更小的时间单位，计量很短的时间用秒。', '倒计时10、9、8用的就是它。',
              '秒的概念', '说说生活中哪里用到秒。', '屏显倒计时图（可不看）。'),
            Q(2, 'oral', '秒针走1小格的时间是多少？', '1秒', ['1秒', '一秒'],
              '秒针走1小格是1秒，走1大格是5秒。', '最小的一格。',
              '1秒', '跟着滴答声拍手，一下就是1秒。', '屏显秒针小格图（可不看）。'),
            Q(3, 'choice', '体育运动比赛计时，一般用什么工具？A. 秒表 B. 直尺 C. 天平',
              'A', [], '秒表用来记录以秒为单位的时间，体育比赛常用。', '计时用的表。',
              '秒表用途', '说说秒表和平时钟表有什么不同。', '屏显秒表图（可不看，选项已口播）。',
              '说字母A或秒表都算对。', {'A': '秒表', 'B': '直尺', 'C': '天平'}),
            Q(4, 'judge', '判断对错：钟表滴答一声的时间大约是1秒。', '对', [],
              '教材原话：钟表滴答一声是1秒，这是感受1秒的好办法。', '滴答一声很短。',
              '1秒感知', '听滴答声估10秒、30秒。', '屏显钟表图（可不看）。'),
            Q(5, 'oral', '说说1秒钟你能做什么事情，再举一个生活中用秒计时的例子。',
              '开放：眨一下眼/拍一下手；跑步比赛/新年倒计时', ['眨', '拍', '跑步', '倒计时', '比赛'],
              '1秒很短，可以眨一下眼、拍一下手；跑步比赛、新年倒计时都用秒计时。',
              '先说1秒能做的事，再说哪里用秒。', '秒的应用', '和家长找3个用秒计时的场景。',
              '屏显生活场景图（可不看）。', '开放题：1秒活动+用秒场景两个要点。'),
          ]),
        M('1分=60秒',
          ['秒针走一圈（60小格），分针正好走1小格，所以1分=60秒。',
           '60秒=1分；半分钟=30秒。',
           '时间单位的进率是60，不是100（1分≠100秒）。'],
          [
            Q(1, 'oral', '1分等于多少秒？', '60', ['60', '六十'],
              '1分=60秒，这是时间单位的重要进率。', '秒针走一圈是多少秒？',
              '分秒进率', '背说1时=60分、1分=60秒。', '屏显进率卡（可不看）。'),
            Q(2, 'oral', '60秒等于几分？', '1分', ['1', '一', '1分', '一分'],
              '60秒=1分，反过来也成立。', '60秒正好是1分。',
              '逆向换算', '60秒=1分、120秒=2分接着说。', '屏显进率卡（可不看）。'),
            Q(3, 'complete', '口头补全：秒针走一圈，分针正好走___小格，所以1分=60秒。', '1',
              ['1', '一'], '秒针走60小格是一圈，分针走1小格是1分，所以1分=60秒。',
              '分针只走了1小格。', '进率推导', '拨钟表模型演示秒针一圈、分针一格。',
              '屏显钟面联动图（可不看）。'),
            Q(4, 'judge', '判断对错：因为1米=100厘米，所以1分=100秒。', '错', [],
              '时间单位是60进制，1分=60秒，不是100秒。长度单位的进率不能搬过来。',
              '时间进率和长度进率一样吗？', '60进制易错', '对比说1米=100厘米、1分=60秒。',
              '屏显进率对比卡（可不看）。'),
            Q(5, 'oral', '半分钟是多少秒？30秒和1分是什么关系？说说你怎么想。',
              '开放：半分钟=30秒，30秒是60秒的一半', ['半', '30', '一半'],
              '1分=60秒，一半就是30秒，所以半分钟=30秒。', '60的一半是多少？',
              '半分概念', '说说30秒能做什么（教材做一做活动）。', '屏显30秒活动图（可不看）。',
              '开放题：30秒与“一半/半分”关系说清。'),
          ]),
     ]}]},
    # ---------------- L02 时间单位换算 ----------------
    {'lesson_no': 2, 'part': '新授', 'pages': '4',
     'title': '时间单位的换算',
     'aliases': ['第二课时', '换算', '2时=120分', '3分=180秒', '1分40秒'],
     'periods': [{'period_no': 1, 'title': '第2课时：时间单位换算', 'modules': [
        M('时与分的换算',
          ['1时=60分。',
           '2时是2个60分，等于120分；4时是4个60分，等于240分。',
           '几时就是几个60分；反过来，120分里有2个60分，是2时。'],
          [
            Q(1, 'oral', '1时等于多少分？', '60', ['60', '六十'],
              '1时=60分。', '和1分=60秒一样的进率。', '时分进率', '齐说1时=60分。',
              '屏显进率卡（可不看）。'),
            Q(2, 'oral', '2时等于多少分？', '120', ['120', '一百二十', '一百二'],
              '2时是2个60分，60加60等于120分。', '2个60是多少？',
              '时化分', '3时、5时各是多少分，接着说。', '屏显换算卡（可不看）。'),
            Q(3, 'complete', '口头说思路：4时是___个60分，所以4时=240分。', '4', ['4', '四'],
              '4时就是4个60分，4乘60等于240分。', '几时就是几个60分。',
              '换算思路', '用“几个60”说说6时、8时。', '屏显思路卡（可不看）。'),
            Q(4, 'choice', '3时等于多少分？A. 30分 B. 180分 C. 300分',
              'B', [], '3时是3个60分，3乘60等于180分。30分和300分都是常见错误。',
              '3个60是多少？', '时化分易错', '对比说3时=180分，不是30分或300分。',
              '屏显选项卡（可不看，选项已口播）。', '说字母B或180分都算对。',
              {'A': '30分', 'B': '180分', 'C': '300分'}),
            Q(5, 'oral', '120分是几时？说说你是怎么想的。', '2时',
              ['2', '二', '2时', '两时', '二时'], '120分里有2个60分，所以是2时。',
              '120里面有几个60？', '分化时', '180分、240分各是几时，说一说。',
              '屏显逆向换算卡（可不看）。', '说出2时并讲清“2个60”即算熟练。'),
          ]),
        M('分与秒的换算及复合单位',
          ['3分是3个60秒，等于180秒。',
           '1分40秒：先把1分换成60秒，再加40秒，等于100秒。',
           '60秒=1分；换算先想进率60。'],
          [
            Q(1, 'oral', '3分等于多少秒？', '180', ['180', '一百八十'],
              '3分是3个60秒，3乘60等于180秒。', '3个60是多少？',
              '分化秒', '2分、5分各是多少秒。', '屏显换算卡（可不看）。'),
            Q(2, 'oral', '1分40秒等于多少秒？', '100', ['100', '一百'],
              '1分=60秒，60加40等于100秒。', '先把1分换成60秒。',
              '复合单位', '2分10秒、1分30秒各是多少秒。', '屏显换算卡（可不看）。'),
            Q(3, 'complete', '口头补全思路：1分40秒，先把1分换成___秒，再加40秒。', '60',
              ['60', '六十'], '1分=60秒，所以先换60秒再加40秒。', '1分等于多少秒？',
              '换算步骤', '完整说一遍1分40秒=100秒的思路。', '屏显思路卡（可不看）。'),
            Q(4, 'choice', '2分10秒等于多少秒？A. 210秒 B. 120秒 C. 130秒',
              'C', [], '2分=120秒，120加10等于130秒。210秒是把2和10直接拼起来的错误。',
              '2分先换成120秒。', '复合单位易错', '对比说2分10秒=130秒，不是210秒。',
              '屏显选项卡（可不看，选项已口播）。', '说字母C或130秒都算对。',
              {'A': '210秒', 'B': '120秒', 'C': '130秒'}),
            Q(5, 'oral', '100秒是几分几秒？说说怎么想。', '1分40秒',
              ['1分40秒', '一分四十秒', '1分40', '一分四十'],
              '100秒=60秒+40秒=1分40秒。', '100里先拿出一个60。',
              '秒化复合', '130秒、90秒各是几分几秒。', '屏显逆向卡（可不看）。',
              '说出1分40秒并讲清60+40即算熟练。'),
          ]),
     ]}]},
    # ---------------- L03 经过时间的计算 ----------------
    {'lesson_no': 3, 'part': '新授', 'pages': '5',
     'title': '经过时间的计算',
     'aliases': ['第三课时', '经过时间', '小明上学', '8:05', '8:20', '时间的计算'],
     'periods': [{'period_no': 1, 'title': '第3课时：经过时间的计算', 'modules': [
        M('计算经过时间',
          ['例2：小明离家8:05，到校8:20，经过15分钟。',
           '方法一：数分针大格，走了3个大格，是15分钟。',
           '方法二：结束分钟减开始分钟，20-5=15（分）。',
           '回顾检验：8:05过15分钟就是8:20。'],
          [
            Q(1, 'oral', '小明8:05离家，8:20到校，他从家走到学校用了多少分钟？', '15',
              ['15', '十五', '15分钟', '十五分钟'], '20减5等于15，用了15分钟。',
              '用到校时间减离家时间。', '经过时间', '完整说一遍例2的算法。',
              '屏显例2钟面图（可不看，时刻已口述）。'),
            Q(2, 'oral', '从8:05到8:20，分针走了几个大格？', '3', ['3', '三'],
              '分针从1走到4，走了3个大格，每大格5分钟，共15分钟。',
              '每个大格5分钟。', '数格法', '用数格法再算8:10到8:30。',
              '屏显分针走动图（可不看）。'),
            Q(3, 'complete', '口头补全算式：20减5等于___，所以经过15分钟。', '15',
              ['15', '十五'], '20-5=15，结束分钟减开始分钟。', '20减5。',
              '相减法', '说说为什么可以用20减5。', '屏显算式卡（可不看）。'),
            Q(4, 'choice', '电影9:10开始，9:40结束，放映了多长时间？A. 30分钟 B. 50分钟 C. 20分钟',
              'A', [], '40减10等于30分钟。', '结束减开始。', '经过时间运用',
              '再算一题：10:15到10:50经过多久。', '屏显选项卡（可不看，选项已口播）。',
              '说字母A或30分钟都算对。', {'A': '30分钟', 'B': '50分钟', 'C': '20分钟'}),
            Q(5, 'oral', '现在上午8:40，商店上午9:00开门，还要等多久才开门？说说你的算法。',
              '20分钟', ['20', '二十', '20分钟', '二十分钟'],
              '9:00就是8:60，60减40等于20分钟；也可以数分针走4个大格。',
              '9:00可以看成8时60分。', '跨整时经过', '说说8:40到9:00分针走了几大格。',
              '屏显做一做情景图（可不看，时刻已口述）。', '说出20分钟并讲清算法即算熟练。'),
          ]),
        M('时刻推算与应用',
          ['开始时刻+经过时间=结束时刻：地铁9:15发车，全程35分钟，9:50到终点。',
           '读作息时间表：8:40—9:20第一节课，9:30—10:10第二节课。',
           '最晚出发时刻=上课时刻-路上时间：8:40上课、走10分钟，最晚8:30出发。'],
          [
            Q(1, 'oral', '地铁9:15从始发站发车，全程需要35分钟，什么时候到达终点站？', '9:50',
              ['9:50', '950', '9点50', '9时50分', '九点五十'],
              '15加35等于50，所以9:50到达。', '分钟加分钟。', '时刻推算',
              '再算：10:20发车行30分钟几点到。', '屏显地铁题图（可不看，条件已口述）。',
              '时刻多种读法均可。'),
            Q(2, 'oral', '8:30从家出发，路上走10分钟，几点到校？', '8:40',
              ['8:40', '840', '8点40', '8时40分', '八点四十'], '30加10等于40，8:40到校。',
              '出发时刻加路上时间。', '时刻推算', '反过来：8:40到校走10分钟几点出发。',
              '屏显情景图（可不看）。'),
            Q(3, 'choice', '第一节课8:40上课，从家到学校要走10分钟，最晚几点出发才能不迟到？A. 8:30 B. 8:50 C. 8:20',
              'A', [], '8:40往前推10分钟是8:30，最晚8:30出发。', '用上课时间减去路上时间。',
              '最晚出发', '说说为什么不能8:50出发。', '屏显作息表（可不看，选项已口播）。',
              '说字母A或8:30都算对。', {'A': '8:30', 'B': '8:50', 'C': '8:20'}),
            Q(4, 'oral', '蓝天小学作息表：第二节课9:30到10:10。上午10:02同学们正在做什么？',
              '上第二节课', ['第二节课', '上课', '上第二节课'],
              '10:02在9:30到10:10之间，正在上第二节课。', '看10:02落在哪个时间段。',
              '读时间表', '再问：10:12在做什么（眼保健操）。', '屏显作息时间表（可不看，时段已口述）。'),
            Q(5, 'oral', '作息表里每节课都是40分钟，第三节课10:25到11:05，课间休息10分钟。第四节课几点开始、几点结束？',
              '11:15开始，11:55结束', ['11:15', '11点15', '11时15分', '11:55', '11点55', '11时55分'],
              '11:05过10分钟是11:15开始；再过40分钟是11:55结束。',
              '先加课间10分钟，再加一节课40分钟。', '规律推算', '验证每节课都是40分钟。',
              '屏显作息时间表（可不看，条件已口述）。', '开放题：开始与结束两个时刻都对才算熟练。'),
          ]),
     ]}]},
    # ---------------- L04 练习一综合 ----------------
    {'lesson_no': 4, 'part': '练习', 'pages': '6-8',
     'title': '练习一：单位选择、估测与大小比较',
     'aliases': ['第四课时', '练习一', '填单位', '比大小', '估测', '跑步比赛'],
     'periods': [{'period_no': 1, 'title': '第4课时：练习一综合', 'modules': [
        M('时间单位的选择与估测',
          ['小红每天大约睡10时；小亮系红领巾大约20秒；爸爸做一顿饭大约35分。',
           '读一遍《登鹳雀楼》少于1分钟；做一遍广播体操多于1分钟。',
           '1分钟能做好多事（如跳绳115个）；闭眼可以估30秒。',
           '跑步比赛用时越少跑得越快。'],
          [
            Q(1, 'oral', '小红每天大约睡10___，括号里填什么时间单位？', '时', ['时', '小时'],
              '睡觉时间较长，用“时”作单位，睡10时。', '睡觉要用很久还是很短？',
              '单位选择', '说说上课40用什么单位。', '屏显填空题图（可不看，题目已口述）。'),
            Q(2, 'oral', '小亮系红领巾大约需要20___？', '秒', ['秒'],
              '系红领巾动作很快，用“秒”，约20秒。', '很快的动作用什么单位？',
              '单位选择', '再举两个用秒作单位的事。', '屏显填空题图（可不看）。'),
            Q(3, 'choice', '爸爸做一顿饭大约需要35___？A. 秒 B. 时 C. 分',
              'C', [], '做一顿饭大约35分钟，用“分”。35秒太短、35时太长。',
              '比1分钟长、比1小时短。', '单位选择', '把秒、分、时各配一个合适的事。',
              '屏显选项卡（可不看，选项已口播）。', '说字母C或“分”都算对。',
              {'A': '秒', 'B': '时', 'C': '分'}),
            Q(4, 'judge', '判断对错：读一遍《登鹳雀楼》这首古诗，用的时间少于1分钟。', '对', [],
              '古诗只有20个字，读一遍少于1分钟；广播体操才多于1分钟。',
              '这首诗很短。', '时长估测', '实际读一遍计时验证。', '屏显古诗图（可不看）。'),
            Q(5, 'oral', '跑步比赛，小明用9秒，小刚用12秒，小强用15秒。谁跑得最快？为什么？',
              '小明最快，因为他用时最少', ['小明', '9秒', '用时最少'],
              '路程相同，用时越少跑得越快，9秒最少，所以小明最快。',
              '用时少就是快还是慢？', '快慢比较', '说说谁最慢（小强15秒）。',
              '屏显跑步成绩图（可不看，成绩已口述）。', '开放题：结论+“用时最少”理由两个要点。'),
          ]),
        M('时间大小比较',
          ['先统一单位再比较。',
           '3时=180分<200分；140秒>2分（120秒）；1时30分=90分。',
           '9分=540秒>90秒；1分15秒=75秒>65秒；4时=240分>24分。'],
          [
            Q(1, 'oral', '3时和200分，哪个大？', '200分', ['200分', '200', '二百'],
              '3时=180分，180分小于200分，所以200分大。', '先把3时换成180分。',
              '统一单位', '再说说是怎么换的。', '屏显比较题图（可不看，题目已口述）。'),
            Q(2, 'oral', '1时30分和90分比，填大于、小于还是等于？', '等于',
              ['等于', '=', '一样大'], '1时30分=60分+30分=90分，两边相等。',
              '1时30分换成多少分？', '等值比较', '再比2时和120分。',
              '屏显比较题图（可不看）。', '说“等于”或“一样大”都算对。'),
            Q(3, 'choice', '140秒和2分比，哪个大？A. 140秒 B. 2分 C. 一样大',
              'A', [], '2分=120秒，140秒大于120秒，所以140秒大。', '2分换成120秒。',
              '秒分比较', '再比100秒和2分。', '屏显选项卡（可不看，选项已口播）。',
              '说字母A或140秒都算对。', {'A': '140秒', 'B': '2分', 'C': '一样大'}),
            Q(4, 'oral', '1分15秒和65秒比，谁大？为什么？', '1分15秒大，等于75秒',
              ['1分15秒', '75', '七十五'], '1分15秒=75秒，75大于65，所以1分15秒大。',
              '1分15秒换成75秒。', '复合比较', '完整说换算和比较两步。',
              '屏显比较题图（可不看）。', '结论+75秒换算两个要点。'),
            Q(5, 'oral', '把9分、90秒、1分15秒按从大到小排一排，说说怎么比。',
              '9分 > 90秒 > 1分15秒', ['9分', '90秒', '1分15秒'],
              '都换成秒：9分=540秒，90秒，1分15秒=75秒；540>90>75。',
              '先都换成秒再排。', '排序综合', '再排一组：2分、100秒、1分50秒。',
              '屏显排序题图（可不看，题目已口述）。', '开放题：顺序正确（9分>90秒>1分15秒）才算熟练。'),
          ]),
     ]}]},
]


def build():
    lessons = json.loads(json.dumps(LESSONS, ensure_ascii=False))
    seen = set()
    nq = nm = np_ = 0
    for l in lessons:
        l['id'] = 'MA-G3S-U1-L%02d' % l['lesson_no']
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
                    for bad in ('看图', '看屏幕', '写一写', '连一连', '圈一圈', '圈出',
                                '抄写', '列竖式', '画一画', '描红'):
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
                'grading': '客观题用 accept 归一化匹配（大小写/空格/标点/冒号不敏感）；开放题 AI 按 answer 要点评判。',
                'voice': '直接朗读 stem；钟面图表信息已语言化；choice 选项已口播；screen_assist 仅作屏显辅助。',
                'mastery': '答对 good 升间隔，模糊 fuzzy 降间隔，错误 weak 归零，艾宾浩斯 [0,1,2,4,7,15,30] 天。',
                'weak_loop': 'weak_tag 标记薄弱点 → remediation 巩固建议 → 同模块低难度题重练。',
                'tutor_bridge': 'import_to_tutor.py --json shuxue_rj_g3s_unit1.json --subject 数学 --prefix 三上数学U1·',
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
              ('MA-G3S-U1', u['subject'], u['edition'], u['grade'], u['unit_no'],
               u['title'], u['theme'], u['textbook_pages'], u['pdf_pages']))
    for l in u['lessons']:
        c.execute('INSERT INTO lesson VALUES (?,?,?,?,?,?,?)',
                  (l['id'], 'MA-G3S-U1', l['lesson_no'], l['part'], l['title'],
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
    ap('# 数学（人教版 2022年第2版）三年级上册 第一单元知识模块与题库')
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
    ap('| 课 | 课时 | 知识模块 | 教材页 |')
    ap('|---|---|---|---|')
    for l in u['lessons']:
        mods = '、'.join(m['name'] for p in l['periods'] for m in p['modules'])
        ap('| L%02d %s | 第%d课时 | %s | %s |' %
           (l['lesson_no'], l['title'], l['periods'][0]['period_no'], mods, l['pages']))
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