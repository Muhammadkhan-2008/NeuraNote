from django.contrib import admin
from .models import Notebook, Source, ChatMessage, QuizResult, StudioOutput, UserProfile

admin.site.register(Notebook)
admin.site.register(Source)
admin.site.register(ChatMessage)
admin.site.register(QuizResult)
admin.site.register(StudioOutput)
admin.site.register(UserProfile)
