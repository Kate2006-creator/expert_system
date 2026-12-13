from django.urls import path
from . import views
app_name='selection'
urlpatterns=[path('',views.home,name='home'),path('start/',views.start,name='start'),path('questions/<int:step>/',views.question,name='question'),path('results/<uuid:pk>/',views.result,name='result'),path('results/<uuid:pk>/edit/',views.edit,name='edit')]
