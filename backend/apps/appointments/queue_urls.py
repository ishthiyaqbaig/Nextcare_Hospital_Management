from django.urls import path

from .queue_views import (
    PublicQueueDisplayView,
    QueueDepartmentListView,
    QueueDisplayBoardView,
    QueueTokenCallView,
    QueueTokenCancelView,
    QueueTokenCollectionView,
    QueueTokenCompleteView,
    QueueTokenDetailView,
    QueueTokenEnsureEncounterView,
    QueueTokenPriorityView,
    QueueTokenRecallView,
    QueueTokenSkipView,
    QueueTokenStartView,
)

urlpatterns = [
    path("departments/", QueueDepartmentListView.as_view(), name="queue-departments"),
    path("public-display/", PublicQueueDisplayView.as_view(), name="queue-public-display"),
    path("tokens/", QueueTokenCollectionView.as_view(), name="queue-tokens-collection"),
    path("tokens/<str:token_id>/call/", QueueTokenCallView.as_view(), name="queue-tokens-call"),
    path("tokens/<str:token_id>/recall/", QueueTokenRecallView.as_view(), name="queue-tokens-recall"),
    path("tokens/<str:token_id>/skip/", QueueTokenSkipView.as_view(), name="queue-tokens-skip"),
    path("tokens/<str:token_id>/cancel/", QueueTokenCancelView.as_view(), name="queue-tokens-cancel"),
    path("tokens/<str:token_id>/priority/", QueueTokenPriorityView.as_view(), name="queue-tokens-priority"),
    path("tokens/<str:token_id>/start/", QueueTokenStartView.as_view(), name="queue-tokens-start"),
    path("tokens/<str:token_id>/complete/", QueueTokenCompleteView.as_view(), name="queue-tokens-complete"),
    path(
        "tokens/<str:token_id>/ensure-encounter/",
        QueueTokenEnsureEncounterView.as_view(),
        name="queue-tokens-ensure-encounter",
    ),
    path("tokens/<str:token_id>/", QueueTokenDetailView.as_view(), name="queue-tokens-detail"),
    path("display/", QueueDisplayBoardView.as_view(), name="queue-display"),
    path(
        "boards/<str:department_id>/display/",
        QueueDisplayBoardView.as_view(),
        name="queue-board-display",
    ),
]
