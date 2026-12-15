from django.contrib import admin

from .models import ChatMessage, ChatSession, KnowledgeDoc


@admin.register(KnowledgeDoc)
class KnowledgeAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "updated"]
    list_filter = ["category"]


class MsgInline(admin.TabularInline):
    model = ChatMessage
    extra = 0
    readonly_fields = ["role", "text", "sources", "flag", "created"]


@admin.register(ChatSession)
class ChatAdmin(admin.ModelAdmin):
    list_display = ["id", "channel", "created", "lead"]
    inlines = [MsgInline]
