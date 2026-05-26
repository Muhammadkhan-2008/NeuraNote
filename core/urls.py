from django.urls import path
from . import views, api_views

urlpatterns = [
    # ── Page views ─────────────────────────────────────────────────────────────
    path('',                            views.landing_view,         name='landing'),
    path('dashboard/',                  views.dashboard_view,       name='dashboard'),
    path('notebook/create/',            views.create_notebook_view, name='create_notebook'),
    path('notebook/<int:pk>/',          views.notebook_view,        name='notebook'),
    path('notebook/<int:pk>/delete/',   views.delete_notebook_view, name='delete_notebook'),
    path('login/',                      views.login_view,           name='login'),
    path('register/',                   views.register_view,        name='register'),
    path('logout/',                     views.logout_view,          name='logout'),

    # ── Sources API ────────────────────────────────────────────────────────────
    path('api/notebook/<int:pk>/source/add/',    api_views.add_source,    name='api_add_source'),
    path('api/notebook/<int:pk>/source/upload/', api_views.upload_source, name='api_upload_source'),
    path('api/notebook/<int:pk>/source/delete/', api_views.delete_source, name='api_delete_source'),
    path('api/notebook/<int:pk>/sources/',       api_views.list_sources,  name='api_list_sources'),

    # ── Chat API ───────────────────────────────────────────────────────────────
    path('api/notebook/<int:pk>/chat/',         api_views.chat,         name='api_chat'),
    path('api/notebook/<int:pk>/chat/history/', api_views.chat_history, name='api_chat_history'),

    # ── Studio API ─────────────────────────────────────────────────────────────
    path('api/notebook/<int:pk>/generate/flashcards/',     api_views.generate_flashcards,    name='api_gen_flashcards'),
    path('api/notebook/<int:pk>/generate/flashcard-html/', api_views.generate_flashcard_html,name='api_gen_fc_html'),
    path('api/notebook/<int:pk>/generate/quiz/',           api_views.generate_quiz,          name='api_gen_quiz'),
    path('api/notebook/<int:pk>/generate/quiz-html/',      api_views.generate_quiz_html,     name='api_gen_quiz_html'),
    path('api/notebook/<int:pk>/generate/mindmap/',        api_views.generate_mindmap,       name='api_gen_mindmap'),
    path('api/notebook/<int:pk>/generate/mindmap-ai/',     api_views.generate_ai_mindmap,    name='api_gen_mindmap_ai'),
    path('api/notebook/<int:pk>/generate/summary/',        api_views.generate_summary,       name='api_gen_summary'),
    path('api/notebook/<int:pk>/generate/podcast/',        api_views.generate_podcast,       name='api_gen_podcast'),
    path('api/notebook/<int:pk>/generate/report/',         api_views.generate_report,        name='api_gen_report'),

    # ── Outputs ────────────────────────────────────────────────────────────────
    path('api/notebook/<int:pk>/outputs/',                        api_views.list_outputs,    name='api_list_outputs'),
    path('api/notebook/<int:pk>/outputs/<int:output_id>/',        api_views.get_output,      name='api_get_output'),
    path('api/notebook/<int:pk>/outputs/delete/',                 api_views.delete_output,   name='api_delete_output'),
    path('api/notebook/<int:pk>/quiz/result/',                    api_views.save_quiz_result,name='api_save_quiz'),
    path('api/notebook/<int:pk>/stats/',                          api_views.get_stats,       name='api_stats'),
    path('api/notebook/<int:pk>/rename/',                         api_views.rename_notebook, name='api_rename'),
    path('api/notebook/<int:pk>/export/pdf/',                     api_views.export_pdf,      name='api_export_pdf'),
]
