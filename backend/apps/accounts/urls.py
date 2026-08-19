from django.urls import path

from .views import (
    RegisterView,
    LoginView,
    LogoutView,
    CurrentUserView,
    TokenRefreshView,
)

urlpatterns = [
    path('register/', RegisterView.as_view(), name='auth-register'),
    path('login/', LoginView.as_view(), name='auth-login'),
    path('logout/', LogoutView.as_view(), name='auth-logout'),
    path('me/', CurrentUserView.as_view(), name='auth-me'),

    # Refresh expired access token
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
]