from django.db import models


class KnowledgeDoc(models.Model):
    title = models.CharField(max_length=150)
    category = models.CharField(max_length=40, default="FAQ")
    text = models.TextField()
    file = models.FileField(upload_to="kb/", blank=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "title"]
        verbose_name = "Knowledge document"

    def __str__(self):
        return self.title


class ChatSession(models.Model):
    channel = models.CharField(max_length=10, choices=[("whatsapp", "WhatsApp"), ("web", "Website")])
    state = models.JSONField(default=dict, blank=True)
    lead = models.ForeignKey("crm.Lead", null=True, blank=True, on_delete=models.SET_NULL)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"Chat {self.id} ({self.channel})"

    def transcript(self):
        return "\n".join(f"{m.get_role_display()}: {m.text}" for m in self.messages.all())


class ChatMessage(models.Model):
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=[("user", "Patient"), ("bot", "Assistant")])
    text = models.TextField()
    sources = models.JSONField(default=list, blank=True)
    flag = models.CharField(max_length=20, blank=True)  # emergency / refusal / booking / handover
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created", "id"]
