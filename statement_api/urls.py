from django.urls import path, include
from .views import upload_pdf

urlpatterns = [
    path('upload-pdf/', upload_pdf, name='upload-pdf'),
]
