"""Question-specific timing in milliseconds. Never send reference answers."""
import re

WINDOWS = {
    'single': (600,8000,12000), 'reading': (1000,8000,15000),
    'choice': (1000,8000,15000), 'math': (1200,10000,30000),
    'english': (3000,12000,60000), 'open': (3500,15000,90000),
    'sort': (4500,20000,150000), 'recite': (4500,20000,180000),
    'retell': (4500,20000,180000), 'aloud': (1500,12000,60000),
}

# Start ASR while listening. The second value is the earliest end for a
# complete answer, measured from the same speech boundary, not after ASR.
# Keep the original silence budgets for incomplete or failed probes.
PROBE_MS = {
    'single': (280, 460), 'reading': (360, 680), 'choice': (360, 650),
    'math': (400, 800), 'open': (520, 1150), 'sort': (560, 1250),
    'recite': (420, 1000), 'english': (800, 2300),
    'retell': (850, 4500), 'aloud': (640, 1500),
}


def question_policy(q, readings=()):
    stem = q.get('stem', '')
    form = q.get('question_form', q.get('type'))
    task = q.get('task_type')
    if readings:
        kind = 'single' if len(readings)==1 and len(readings[0][0])==1 else 'reading'
    elif form in ('choice','judge','选择','判断') or q.get('options') and form != '口答':
        kind = 'choice'
    elif '背诵' in (task,form) or '背诵' in stem:
        kind = 'recite'
    elif task=='排序' or re.search('按.{0,12}顺序|排一排|排序|先后顺序',stem):
        kind = 'sort'
    elif re.search('复述|用自己的话',stem):
        kind = 'retell'
    elif task=='朗读' or form=='speech' and '朗读' in stem:
        kind = 'aloud'
    else:
        kind = {'数学':'math','英语':'english'}.get(q['_subject'],'open')
    quiet,first,limit = WINDOWS[kind]
    reason = bool(re.search('为什么|理由|原因|从哪|怎么知道|哪件事让你|说说你的依据|说明依据',stem))
    parts = q.get('parts')
    count = len(parts) if isinstance(parts,list) and len(parts)>1 else 0
    if kind=='math' and count and not all(isinstance(part,dict) and not str(part.get('numeric_answer','N/A')).startswith('N/A') for part in parts):
        count = 0
    pool = q.get('solution_set')
    if q.get('answer_policy')=='at_least_n':
        required=q.get('min_hits') or (pool.get('n') if isinstance(pool,dict) else None)
        if isinstance(required,int):
            count=required
    match = re.search(r'([两二三四五六2-6])(?:个小标题|个事件|个要点|点理由|个方面|层意思|个画面分别)',stem)
    if match:
        count = dict(zip('两二三四五六',[2,2,3,4,5,6])).get(match[1],int(match[1]) if match[1].isdigit() else 2)
    if kind=='sort' and '小标题：' in q.get('screen_text',''):
        count = q['screen_text'].split('小标题：')[1].splitlines()[0].count('；')+1
    ref = str(q.get('text_ref') or '')
    if kind=='recite' and q.get('_evaluation_mode')=='manual_audio' and (not ref or ref.startswith('N/A')):
        ref=str(q.get('answer') or '')
        if ref.startswith(('以本地教材','以教材')) or '原文不嵌入' in ref:
            ref=''
    chars = len(re.findall(r'[一-龥]',ref)) if kind=='recite' and not ref.startswith('N/A') else 0
    if kind=='reading':
        # 屏幕上的词已经显示给孩子，只传字数：没听够字数就多等一会儿，不在词间停顿时收音。
        chars = sum(map(len, dict.fromkeys(word for word, _, _ in readings)))
    check, finish = PROBE_MS[kind]
    if kind in ('choice','math') and (reason or count>1):
        finish = 1150
    if (kind in ('recite','sort') and not (chars or count)):
        finish = quiet
    return dict(kind=kind, quiet=quiet, first=first, limit=limit, reason=reason,
                points=count, chars=chars, probe=True, check=check,
                extra={'english':3000,'math':1500,'open':2500,'reading':1500}.get(kind,4000),
                grace=finish-check, commands=['我说完了','回答完毕','答完了','我说好了'],
                more=['因为','然后','还有','接下来','所以','以及','但是','不对','我改成'])
