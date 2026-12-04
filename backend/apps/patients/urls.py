from django.urls import path

from .views import PatientCollectionView

urlpatterns = [
    path("", PatientCollectionView.as_view(), name="patients-collection"),
]
