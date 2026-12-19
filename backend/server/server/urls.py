from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from accounts import views as accounts
from enrollments import views as enrollments
from sections import views as sections

from .views import StatisticsView, health

admin.site.site_header = "Форма · Администрирование"
admin.site.site_title = "Форма"
admin.site.index_title = "Управление спортивными секциями"

router = SimpleRouter(use_regex_path=False)
router.register("sports", sections.SportViewSet, basename="sport")
router.register("venues", sections.VenueViewSet, basename="venue")
router.register("sections", sections.SectionViewSet, basename="section")
router.register("groups", sections.TrainingGroupViewSet, basename="training-group")
router.register("enrollments", enrollments.EnrollmentViewSet, basename="enrollment")

api_patterns = [
    path("health/", health, name="health"),
    path("auth/register/", accounts.RegisterView.as_view(), name="register"),
    path("auth/login/", accounts.LoginView.as_view(), name="login"),
    path("auth/refresh/", accounts.RefreshView.as_view(), name="refresh"),
    path("auth/me/", accounts.MeView.as_view(), name="me"),
    path("users/", accounts.UserListView.as_view(), name="user-list"),
    path("users/<int:pk>/role/", accounts.UserRoleView.as_view(), name="user-role"),
    path("groups/<int:pk>/apply/", enrollments.ApplyView.as_view(), name="enrollment-apply"),
    path("coach/enrollments/", enrollments.CoachEnrollmentListView.as_view(), name="coach-enrollments"),
    path("stats/", StatisticsView.as_view(), name="statistics"),
    *router.urls,
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(api_patterns)),
]
