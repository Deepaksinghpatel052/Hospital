from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.views.decorators.http import require_POST

from core.permissions import module_required
from core.utils import validate_upload

from . import engine
from .models import ChatSession, KnowledgeDoc


def _session(request, channel):
    key = f"chat_{channel}"
    s = ChatSession.objects.filter(id=request.session.get(key)).first()
    if not s:
        s = ChatSession.objects.create(channel=channel)
        request.session[key] = s.id
    return s


@module_required("assistant")
def simulator(request):
    s = _session(request, "whatsapp")
    return render(request, "assistant/simulator.html", {"chat": s, "msgs": s.messages.all()})


@require_POST
@module_required("assistant")
def send(request):
    channel = "web" if request.POST.get("channel") == "web" else "whatsapp"
    text = request.POST.get("text", "").strip()
    if not text:
        return JsonResponse({"ok": False, "error": "Type a message."}, status=400)
    return JsonResponse({"ok": True, **engine.reply(_session(request, channel), text)})


@require_POST
@module_required("assistant")
def reset(request):
    channel = "web" if request.POST.get("channel") == "web" else "whatsapp"
    request.session.pop(f"chat_{channel}", None)
    return JsonResponse({"ok": True})


@module_required("kb")
def knowledge(request):
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "reindex":
            engine.build_index(force=True)
            messages.success(request, f"Re-indexed {len(engine._INDEX['chunks'])} passages.")
        elif action == "add":
            title, text = request.POST.get("title", "").strip(), request.POST.get("text", "").strip()
            f = request.FILES.get("file")
            if f:
                try:
                    validate_upload(f, [".txt", ".pdf"])
                    if f.name.lower().endswith(".pdf"):
                        from pypdf import PdfReader
                        text = "\n".join((p.extract_text() or "") for p in PdfReader(f).pages)
                    else:
                        text = f.read().decode("utf-8", errors="ignore")
                    title = title or f.name
                except ValidationError as e:
                    messages.error(request, e.messages[0])
                    return redirect("assistant:knowledge")
            if title and text:
                KnowledgeDoc.objects.create(title=title[:150], category=request.POST.get("category", "FAQ")[:40],
                                            text=engine.clean(text)[:50000])
                engine.build_index(force=True)
                messages.success(request, "Added to the knowledge base and re-indexed.")
            else:
                messages.error(request, "Give a title and text (or upload a file).")
        return redirect("assistant:knowledge")
    q = request.GET.get("q", "").strip()
    return render(request, "assistant/knowledge.html", {
        "docs": KnowledgeDoc.objects.all(), "q": q, "results": engine.search(q) if q else None,
        "answer": engine.kb_answer(q)[0] if q else None, "chats": ChatSession.objects.prefetch_related("messages")[:10]})
