from django.urls import path
from . import views

urlpatterns = [
    # path('update/<uuid:appointment_id>/', views.agent_update_position, name='tracking-update'),
    # path('<uuid:appointment_id>/',        views.get_tracking,           name='tracking-get'),
    # path('active-agents/',               views.get_all_active_agents,  name='tracking-all'),
    path('update/<uuid:appointment_id>/',       views.agent_update_position, name='tracking-update'),
    path('alert/<uuid:appointment_id>/',        views.agent_send_alert,      name='tracking-alert'),
    path('clear-alert/<uuid:appointment_id>/',  views.agent_clear_alert,     name='tracking-clear-alert'),
    path('<uuid:appointment_id>/',              views.get_tracking,          name='tracking-get'),
    path('active-agents/',                      views.get_all_active_agents, name='tracking-all'),
]