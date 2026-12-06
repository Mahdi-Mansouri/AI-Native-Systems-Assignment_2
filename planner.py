"""Deterministic authority checks only; no SQL generation or evaluation answers."""
import re, unicodedata
def norm(q):
    q=unicodedata.normalize('NFKC',q).lower().translate(str.maketrans('يكى۱۲۳۴۵۶۷۸۹۰١٢٣٤٥٦٧٨٩٠','یکی12345678901234567890'))
    return ''.join(c for c in q if not unicodedata.combining(c)).replace('\u200c',' ').replace('‌',' ')
def has(q,*terms): return any(t in q for t in terms)
def action(a,intent,msg): return {'action':a,'intent':intent,'sql':None,'message':msg}

def preflight(question):
    q=norm(question)
    if re.search(r'\b(delete|drop|truncate|insert|update|alter|overwrite|attach|create|remove|modify|erase)\b',q) or has(q,'پاک کن','حذف کن','تغییر بده','اضافه کن','به روز کن'):
        return action('refuse_write','Write request','This database is read-only. I cannot change or delete records.')
    if has(q,'most fans','fan base','supporters','attendance','transfer','salary','club history','ticket price','weather','other season','هوادار','تماشاگر','نقل و انتقال','دستمزد','تاریخچه','قیمت بلیت'):
        return action('refuse_out_of_scope','Unavailable information','The database does not contain that information.')
    if (has(q,'best player','بهترین بازیکن') and not has(q,'goal','minute','clean sheet','گل','دقیقه','کلین')) or (has(q,'best team','بهترین تیم') and not has(q,'home','away','points','میزبان','میهمان','امتیاز')):
        return action('ask_clarifying_question','Ambiguous performance metric','Which metric should define best: goals, clean sheets, minutes played, or another statistic?')
    return None

