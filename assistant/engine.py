"""
Patient assistant engine shared by the WhatsApp simulator and the website widget.
Order of checks: emergency -> medical advice refusal -> handover -> booking flow -> knowledge-base answer.
Answers come only from the hospital knowledge base (BM25 retrieval). Claude writes the answer when a key is
set and AI_MOCK is off; otherwise the top retrieved passage is returned (works offline).
"""
import re
from datetime import timedelta

import bleach
from django.conf import settings
from django.utils import timezone
from rank_bm25 import BM25Okapi

from config import demo_config as C
from core.models import HospitalSettings

from .models import ChatMessage, ChatSession, KnowledgeDoc

_INDEX = {"version": None, "bm25": None, "chunks": []}
WORD = re.compile(r"[a-z0-9]+")
STOP = set("a an the is are was what when where which who how do does i my me you your to of for in on at and or "
           "can be with it this that please tell about there any".split())


SUFFIXES = ("ists", "ings", "ies", "ist", "ing", "es", "s", "y")


def stem(w):
    for _ in range(2):  # very light stemming: cardiologist/cardiology -> cardiolog, timings -> tim
        for suf in SUFFIXES:
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[: -len(suf)]
                break
    return w


def tokenize(text):
    return [stem(w) for w in WORD.findall(text.lower()) if w not in STOP]


def chunk_text(text, size=55):
    """Split into chunks of whole sentences (about `size` words each)."""
    sentences = [x.strip() for x in re.split(r"(?<!Dr\.)(?<!Mr\.)(?<!Ms\.)(?<=[.!?])\s+(?=[A-Z])", text.strip()) if x.strip()]
    chunks, cur = [], []
    for sent in sentences:
        if cur and len(" ".join(cur + [sent]).split()) > size:
            chunks.append(" ".join(cur))
            cur = []
        cur.append(sent)
    if cur:
        chunks.append(" ".join(cur))
    return chunks or [text]


EXPAND = {  # patient words -> words used in the hospital documents
    "where": "address directions reach location", "located": "address directions", "location": "address directions",
    "reach": "address directions", "cost": "price costs rs fee", "price": "costs rs", "charges": "fee costs rs",
    "fees": "fee", "sit": "opd", "available": "opd", "insurance": "insurance tpa cashless",
    "mediclaim": "insurance tpa", "cashless": "insurance tpa", "ambulance": "emergency 108", "contact": "phone whatsapp",
    "number": "phone", "parking": "parking", "lab": "laboratory", "medicine shop": "pharmacy",
}


def build_index(force=False):
    latest = KnowledgeDoc.objects.order_by("-updated").values_list("updated", flat=True).first()
    version = (KnowledgeDoc.objects.count(), latest)
    if not force and _INDEX["version"] == version and _INDEX["bm25"]:
        return _INDEX
    chunks = []
    for d in KnowledgeDoc.objects.all():
        for c in chunk_text(d.text):
            chunks.append({"title": d.title, "category": d.category, "text": c})
    _INDEX["chunks"] = chunks
    corpus = [tokenize(c["title"] + " " + c["text"]) for c in chunks]
    _INDEX["sets"] = [set(t) for t in corpus]
    _INDEX["bm25"] = BM25Okapi(corpus) if chunks else None
    _INDEX["version"] = version
    return _INDEX


def search(query, k=None):
    k = k or C.AI_TOP_K
    idx = build_index()
    if not idx["bm25"]:
        return []
    low = query.lower()
    extra = " ".join(v for k, v in EXPAND.items() if re.search(r"\b" + re.escape(k) + r"\b", low))
    q = tokenize(query + " " + extra)
    if not q:
        return []
    bm = idx["bm25"].get_scores(q)
    # BM25 plus a small term-overlap bonus (keeps tiny knowledge bases working); a passage must share a word
    overlap = [len(set(q) & s) for s in idx["sets"]]
    scores = [float(bm[i]) + 0.1 * overlap[i] for i in range(len(bm))]
    ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
    return [dict(idx["chunks"][i], score=round(scores[i], 2)) for i in ranked if overlap[i] > 0]


def clean(text):
    return bleach.clean(text or "", tags=[], strip=True)


def has_any(text, words):
    t = " " + text.lower() + " "
    return any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t) for w in words)


def emergency_reply():
    hs = HospitalSettings.get()
    return (f"🚨 This sounds like it could be an emergency. Please call our 24x7 Emergency at {hs.emergency_number} "
            f"or call 108 for an ambulance right now. If you can, come straight to our Emergency department. "
            f"I am also alerting our front desk team to call you.")


def refusal_reply():
    hs = HospitalSettings.get()
    return ("I'm sorry, I can't give medical advice, diagnosis or medicine and dosage information. "
            "Please consult one of our doctors - I can book an appointment for you. Just type 'book'. "
            f"If it is urgent, call {hs.emergency_number}.")


def ask_claude(question, passages):
    import anthropic
    hs = HospitalSettings.get()
    context = "\n\n".join(f"[{i + 1}] {p['title']}: {p['text']}" for i, p in enumerate(passages))
    system = (f"You are the patient help assistant of {hs.name}. Answer ONLY using the passages given. "
              "If the answer is not in the passages, say you don't know and offer to connect to the front desk. "
              "Never give a diagnosis, medical opinion, medicine name or dosage. Keep answers under 80 words, "
              "plain text, simple English.")
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    msg = client.messages.create(model=settings.ANTHROPIC_MODEL, max_tokens=300, system=system,
                                 messages=[{"role": "user", "content": f"Passages:\n{context}\n\nQuestion: {question}"}])
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


def kb_answer(question):
    passages = search(question)
    if not passages:
        return ("I don't have that information yet. Type 'front desk' and our team will call you back, "
                "or type 'book' to book an appointment."), []
    sources = [p["title"] for p in passages[:3]]
    if not settings.AI_MOCK:
        try:
            return ask_claude(question, passages), sources
        except Exception:
            pass  # fall back to mock answer so the demo never breaks
    text = passages[0]["text"]
    if len(passages) > 1 and passages[1]["title"] == passages[0]["title"]:
        text += " " + passages[1]["text"]
    return text, sources[:1]


# ---------------- booking flow -----------------
BOOK_WORDS = ["book", "appointment", "appoint", "consult", "slot", "see a doctor", "see doctor"]
HANDOVER_WORDS = ["front desk", "human", "staff", "talk to", "call me", "callback", "call back", "agent", "person"]


def _pick(text, options):
    """options: list of (label, value). Accept number or name fragment."""
    t = text.strip().lower()
    if t.isdigit() and 1 <= int(t) <= len(options):
        return options[int(t) - 1][1]
    for label, value in options:
        if t and (t in label.lower() or label.lower() in t):
            return value
    return None


def _numbered(options):
    return "\n".join(f"{i + 1}. {label}" for i, (label, _) in enumerate(options))


def booking_step(session, text):
    from hospital.models import Department, Doctor
    from hospital.services import BookingError, book, find_or_create_patient, free_slots

    st = session.state
    step = st.get("step")
    today = timezone.localdate()

    if step is None:
        st["step"] = "dept"
        depts = [(d.name, d.id) for d in Department.objects.all()]
        # allow "book cardiology" directly
        dep = next((v for lab, v in depts if lab.lower() in text.lower()), None)
        if dep:
            st["dept"] = dep
            return _ask_doctor(st)
        return "Sure, let's book an appointment. Which department?\n" + _numbered(depts) + "\n(Reply with the number)"
    if step == "dept":
        dep = _pick(text, [(d.name, d.id) for d in Department.objects.all()])
        if not dep:
            return "Please reply with the department number from the list."
        st["dept"] = dep
        return _ask_doctor(st)
    if step == "doctor":
        docs = [(f"{d.name}", d.id) for d in Doctor.objects.filter(department_id=st["dept"], active=True)]
        doc = _pick(text, docs)
        if not doc:
            return "Please reply with the doctor number."
        st["doctor"] = doc
        st["step"] = "date"
        days = _next_days(Doctor.objects.get(id=doc))
        st["days"] = [d.isoformat() for d in days]
        if not days:
            st.clear()
            return "Sorry, this doctor has no free slots in the next 2 weeks. Type 'front desk' and we will call you."
        return "Which day suits you?\n" + _numbered([(d.strftime("%a %d-%m-%Y"), d) for d in days])
    if step == "date":
        days = [timezone.datetime.fromisoformat(d).date() for d in st["days"]]
        day = _pick(text, [(d.strftime("%a %d-%m-%Y"), d) for d in days])
        if not day:
            return "Please reply with the day number."
        doctor = Doctor.objects.get(id=st["doctor"])
        slots = free_slots(doctor, day)[:8]
        st["date"] = day.isoformat()
        st["slots"] = [s.strftime("%H:%M") for s in slots]
        st["step"] = "slot"
        return "These times are free:\n" + _numbered([(s.strftime("%I:%M %p"), s) for s in slots])
    if step == "slot":
        slot = _pick(text, [(s, s) for s in st["slots"]])
        if not slot:
            return "Please reply with the time number."
        st["slot"] = slot
        st["step"] = "name"
        return "Great. What is the patient's full name?"
    if step == "name":
        name = clean(text).strip()
        if len(name) < 2:
            return "Please type the patient's name."
        st["name"] = name[:100]
        st["step"] = "mobile"
        return "And the 10-digit mobile number?"
    if step == "mobile":
        digits = "".join(ch for ch in text if ch.isdigit())
        if len(digits) < 10:
            return "Please type a 10-digit mobile number."
        doctor = Doctor.objects.get(id=st["doctor"])
        day = timezone.datetime.fromisoformat(st["date"]).date()
        patient, _ = find_or_create_patient(st["name"], digits[-10:])
        try:
            a = book(doctor, day, st["slot"], patient, source="ai")
        except BookingError as e:
            st["step"] = "date"
            return f"{e} Reply with a day number again:\n" + _numbered(
                [(timezone.datetime.fromisoformat(d).strftime("%a %d-%m-%Y"), d) for d in st["days"]])
        st.clear()
        st["last_appt"] = a.appt_id
        from crm import messaging
        messaging.send("confirmation", patient.name, patient.mobile, trigger="AI booking",
                       doctor=doctor.name, date=a.date.strftime("%d-%m-%Y"), time=a.time.strftime("%I:%M %p"),
                       appt_id=a.appt_id)
        return (f"✅ Booked! Appointment ID {a.appt_id} with {doctor.name} on {a.date:%d-%m-%Y} at "
                f"{a.time:%I:%M %p}. Please come 15 minutes early with any old reports. Reply 'cancel' to cancel.")
    st.clear()
    return "Let's start again. Type 'book' to book an appointment."


def _ask_doctor(st):
    from hospital.models import Doctor
    st["step"] = "doctor"
    docs = Doctor.objects.filter(department_id=st["dept"], active=True)
    return "Which doctor would you like to see?\n" + _numbered([(f"{d.name} ({d.qualifications})", d.id) for d in docs])


def _next_days(doctor):
    from hospital.services import free_slots
    out = []
    today = timezone.localdate()
    for i in range(14):
        d = today + timedelta(days=i)
        if free_slots(doctor, d):
            out.append(d)
        if len(out) == 4:
            break
    return out


def handover(session, reason="Patient asked to talk to the front desk"):
    from crm.models import Lead
    if session.lead_id:
        return "Our front desk already has your request and will call you shortly."
    st = session.state
    lead = Lead.objects.create(name=st.get("name") or "WhatsApp patient", mobile=st.get("mobile", "98XXXXXXXX"),
                               source="ai", details=reason, created=timezone.now(),
                               follow_up_date=timezone.localdate(), chat_transcript=session.transcript())
    session.lead = lead
    session.save(update_fields=["lead"])
    return f"I've passed your chat to our front desk team (request #{lead.id}). They will call you back shortly."


def reply(session, text):
    """Returns dict(text, sources, flag). Records both messages."""
    text = clean(text)[:1000]
    ChatMessage.objects.create(session=session, role="user", text=text)
    st = session.state
    flag, sources = "", []
    low = text.lower().strip()

    if has_any(low, C.EMERGENCY_KEYWORDS):
        out, flag = emergency_reply(), "emergency"
        st.clear()
        session.save()
        handover(session, reason="EMERGENCY keywords in chat: " + text[:200])
    elif has_any(low, C.MEDICAL_ADVICE_KEYWORDS):
        out, flag = refusal_reply(), "refusal"
    elif low in ("cancel", "stop", "restart", "menu", "hi", "hello", "hey") and st.get("step"):
        st.clear()
        out = "Okay, cancelled. How can I help? You can ask about doctors, timings, packages or type 'book'."
    elif has_any(low, HANDOVER_WORDS) and not st.get("step"):
        out, flag = handover(session), "handover"
    elif st.get("step") or has_any(low, BOOK_WORDS):
        out, flag = booking_step(session, text), "booking"
    elif low in ("hi", "hello", "hey", "hii", "namaste"):
        hs = HospitalSettings.get()
        out = (f"Hello! 👋 I'm the {hs.name} assistant. I can tell you about doctors, OPD timings, health packages, "
               "insurance, visiting hours, and book an appointment. What would you like to know?")
    else:
        out, sources = kb_answer(text)
    out = clean(out)
    session.save()
    ChatMessage.objects.create(session=session, role="bot", text=out, sources=sources, flag=flag)
    return {"text": out, "sources": sources, "flag": flag}
