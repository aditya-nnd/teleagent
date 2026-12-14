import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
IST=ZoneInfo('Asia/Kolkata')
COMMAND=re.compile(r'(?m)^\s*/answer\s+([\w-]+)\s+ANSWER\b',re.I)
TEST_COMMAND=re.compile(r"(?i)\b(?:send|reply with|submit)\s+/test_agent[ \t]+HASH\b")

def requires_answer(text):
    if (text.lstrip().startswith("TDS ") and "Total marks earned:" in text) or feedback(text): return False
    return bool(task_id(text) or TEST_COMMAND.search(text))

def task_id(text):
    m=COMMAND.search(text); return m[1] if m else None

def deadline(text, date):
    m=re.search(r'within\s+(\d+)\s+minutes?',text,re.I)
    if m: return date+timedelta(minutes=int(m[1]))
    m=re.search(r'Deadline:\s*(\d{1,2})\s+([A-Za-z]+)(?:\s+(\d{4}))?,?\s+(\d{1,2}:\d{2})\s*(am|pm)\s*IST',text,re.I)
    if m:
        day,month,year,clock,ampm=m.groups(); local=date.astimezone(IST)
        try:
            d=datetime.strptime(f'{day} {month[:3]} {year or local.year} {clock} {ampm.upper()}','%d %b %Y %I:%M %p').replace(tzinfo=IST)
            if not year and d < local-timedelta(days=180): d=d.replace(year=d.year+1)
            return d
        except ValueError: pass
    return None

def format_answer(task,answer):
    if not requires_answer(task): raise ValueError('No supported submission command requested')
    answer=answer.strip(); tid=task_id(task)
    if tid:
        prefix='/answer '+tid+' '
        if answer.startswith(prefix): answer=answer[len(prefix):].strip()
        if answer.startswith('/'): raise ValueError('Unexpected command')
        if re.search(r'40.character Git blob hash',task,re.I):
            m=re.match(r'^([0-9a-f]{40})\b',answer,re.I)
            if not m: raise ValueError('Expected Git blob hash')
            answer=m[1]
        if not answer or answer=='ANSWER': raise ValueError('Missing answer')
        answer=prefix+answer
    else:
        m=re.fullmatch(r'(?:/test_agent[ \t]+)?([0-9a-f]{40})',answer,re.I)
        if not m: raise ValueError('Expected test hash')
        answer='/test_agent '+m[1].lower()
    if any(line.lstrip().startswith('/') for line in answer.splitlines()[1:]): raise ValueError('Additional command not allowed')
    if len(answer)>4000: raise ValueError('Answer too long')
    return answer

def feedback(text):
    t=text.strip().lower()
    if re.match(r'^(?:❌\s*)?(?:incorrect|wrong answer|invalid answer|try again)\b',t): return 'rejected'
    if re.match(r'^(?:✅\s*)?(?:correct|accepted|answer accepted)\b',t): return 'accepted'
    if re.match(r'^(?:submission |task )?(?:expired|closed|deadline passed)\b',t): return 'expired'
    return None

def game_titles(text):
    return [m.group(1).strip() for m in re.finditer(r'^([^\n]+?)\s*·\s*\d+(?:\.\d+)?\s+marks?\s*$',text,re.M|re.I)]
