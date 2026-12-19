from django.db.models import Count, Q
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from accounts.roles import Role
from enrollments.models import Enrollment
from sections.models import Section, Sport, TrainingGroup, Venue


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    return Response({"status": "ok"})


class StatisticsView(APIView):
    permission_classes = [RolePermission]
    allowed_roles = (Role.ADMIN,)

    def get(self, request):
        sections = Section.objects.aggregate(total=Count("pk"), published=Count("pk", filter=Q(is_published=True)))
        enrollments = Enrollment.objects.aggregate(
            total=Count("pk"),
            **{status: Count("pk", filter=Q(status=status)) for status in Enrollment.Status.values},
        )
        return Response({
            "sports": Sport.objects.count(),
            "venues": Venue.objects.count(),
            "sections": sections,
            "groups": TrainingGroup.objects.count(),
            "enrollments": enrollments,
        })
