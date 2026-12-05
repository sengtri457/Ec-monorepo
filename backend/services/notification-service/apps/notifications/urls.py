from django.urls import path
from apps.notifications.views import (
    HealthCheckView,
    CreateNotificationView,
    NotificationListView,
    NotificationDetailView,
    NotificationUnreadCountView,
    NotificationMarkReadView,
    NotificationMarkAllReadView,
)

urlpatterns = [
    path('health/', HealthCheckView.as_view(), name='health-check'),
    path('internal/notifications/', CreateNotificationView.as_view(), name='internal-create-notification'),
    path('api/v1/notifications/', NotificationListView.as_view(), name='notification-list'),
    path('api/v1/notifications/unread-count/', NotificationUnreadCountView.as_view(), name='notification-unread-count'),
    path('api/v1/notifications/mark-all-read/', NotificationMarkAllReadView.as_view(), name='notification-mark-all-read'),
    path('api/v1/notifications/<uuid:id>/read/', NotificationMarkReadView.as_view(), name='notification-mark-read'),
    path('api/v1/notifications/<uuid:id>/', NotificationDetailView.as_view(), name='notification-detail'),
]
