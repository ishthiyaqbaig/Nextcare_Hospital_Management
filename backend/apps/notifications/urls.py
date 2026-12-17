from django.urls import path

from .views import (
    CommunicationDispatchCollectionView,
    CommunicationDispatchRetryView,
    CommunicationEventIngestView,
    HospitalAnnouncementCollectionView,
    NotificationListView,
    NotificationMarkAllReadView,
    NotificationMarkReadView,
    NotificationPreferenceView,
    NotificationTemplateCollectionView,
    NotificationUnreadCountView,
)

urlpatterns = [
    path("", NotificationListView.as_view(), name="notifications-list"),
    path("unread-count/", NotificationUnreadCountView.as_view(), name="notifications-unread-count"),
    path("read-all/", NotificationMarkAllReadView.as_view(), name="notifications-mark-all-read"),
    path(
        "<uuid:notification_id>/read/",
        NotificationMarkReadView.as_view(),
        name="notifications-mark-read",
    ),
    path("preferences/", NotificationPreferenceView.as_view(), name="notifications-preferences"),
    path("templates/", NotificationTemplateCollectionView.as_view(), name="notifications-templates"),
    path("dispatches/", CommunicationDispatchCollectionView.as_view(), name="notifications-dispatches"),
    path(
        "dispatches/<str:dispatch_id>/retry/",
        CommunicationDispatchRetryView.as_view(),
        name="notifications-dispatch-retry",
    ),
    path("announcements/", HospitalAnnouncementCollectionView.as_view(), name="notifications-announcements"),
    path("events/", CommunicationEventIngestView.as_view(), name="notifications-events-ingest"),
]
