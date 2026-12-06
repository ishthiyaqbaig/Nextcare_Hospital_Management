from django.urls import path

from .queue_views import (
    QueueDisplayBoardView,
    QueueTokenCallView,
    QueueTokenCollectionView,
    QueueTokenCompleteView,
    QueueTokenDetailView,
    QueueTokenEnsureEncounterView,
    QueueTokenRecallView,
    QueueTokenSkipView,
    QueueTokenStartView,
)

urlpatterns = [
    path("tokens/", QueueTokenCollectionView.as_view(), name="queue-tokens-collection"),
    path("tokens/<str:token_id>/call/", QueueTokenCallView.as_view(), name="queue-tokens-call"),
    path("tokens/<str:token_id>/recall/", QueueTokenRecallView.as_view(), name="queue-tokens-recall"),
    path("tokens/<str:token_id>/skip/", QueueTokenSkipView.as_view(), name="queue-tokens-skip"),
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
