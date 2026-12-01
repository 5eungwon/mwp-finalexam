from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from events import views

router = DefaultRouter()
router.register('events', views.EventViewSet, basename='event')
router.register('posts', views.PostViewSet, basename='post')
legacy = DefaultRouter()
legacy.register('Post', views.LecturePostViewSet, basename='legacy-post')
urlpatterns = [path('admin/', admin.site.urls), path('api/auth/token/', views.LoginToken.as_view()),
               path('api-token-auth/', views.LoginToken.as_view()),
               path('api/me/', views.me), path('api/', include(router.urls)), path('api_root/', include(legacy.urls)),
               path('login/', views.web_login, name='login'), path('logout/', views.web_logout, name='logout'),
               path('', views.gallery, name='gallery'), path('events/<int:pk>/', views.event_detail, name='detail'),
               path('events/<int:pk>/image/', views.web_image, name='web-image'),
               path('events/<int:pk>/review/', views.web_review, name='web-review'),
               path('events/<int:pk>/delete/', views.web_delete, name='web-delete')]
