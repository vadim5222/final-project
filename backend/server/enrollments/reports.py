from datetime import timedelta
from io import BytesIO
from itertools import chain
from re import sub
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from django.db.models import Count, Max, Min, Q
from django.db.models.functions import TruncDate, TruncMonth, TruncYear
from django.http import FileResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from .feature_views import StaffView, participant_name
from .models import Attendance, Enrollment
from .training import DatesSerializer


class ReportQuery(DatesSerializer):
    sport = serializers.IntegerField(min_value=1, required=False)
    group = serializers.IntegerField(min_value=1, required=False)
    analytics = serializers.BooleanField(default=False)


def date_filters(query, field):
    return {
        f"{field}__{lookup}": query[name]
        for name, lookup in (("start", "gte"), ("end", "lte")) if name in query
    }


def application_trend(enrollments, query):
    observed = enrollments.aggregate(start=Min("created_at__date"), end=Max("created_at__date"))
    if observed["start"] is None:
        return {"unit": "day", "points": []}
    start = query.get("start", observed["start"])
    end = query.get("end", observed["end"])
    span = (end - start).days
    if span <= 31:
        unit = "day"
        expression = TruncDate("created_at")
    elif span <= 730:
        unit = "month"
        expression = TruncMonth("created_at", tzinfo=timezone.get_default_timezone())
    else:
        unit = "year"
        expression = TruncYear("created_at", tzinfo=timezone.get_default_timezone())
    counts = dict(enrollments.order_by().annotate(period=expression).values("period").annotate(
        total=Count("pk"),
    ).values_list("period", "total"))
    if unit == "day":
        periods = [start + timedelta(days=index) for index in range(span + 1)]
    elif unit == "month":
        first = start.year * 12 + start.month - 1
        last = end.year * 12 + end.month - 1
        periods = [start.replace(year=index // 12, month=index % 12 + 1, day=1) for index in range(first, last + 1)]
        counts = {period.date(): total for period, total in counts.items()}
    else:
        counts = {period.date(): total for period, total in counts.items()}
        years = range(start.year, end.year + 1)
        periods = [start.replace(year=year, month=1, day=1) for year in years] if len(years) <= 30 else sorted(counts)
    return {"unit": unit, "points": [{"date": date, "count": counts.get(date, 0)} for date in periods]}


def report_analytics(groups, query):
    enrollments = Enrollment.objects.filter(group__in=groups, **date_filters(query, "created_at__date"))
    statuses = enrollments.aggregate(**{
        status: Count("pk", filter=Q(status=status)) for status in Enrollment.Status.values
    })
    attendance = Attendance.objects.filter(
        training__group__in=groups, **date_filters(query, "training__date"),
    ).aggregate(marked=Count("pk"), present=Count("pk", filter=Q(present=True)))
    return {
        "statuses": statuses,
        "attendance": attendance,
        "trend": application_trend(enrollments, query),
    }


class ReportsView(StaffView):
    def scope(self, request):
        serializer = ReportQuery(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        query = serializer.validated_data
        groups = self.groups()
        if sport := query.get("sport"):
            groups = groups.filter(section__sport_id=sport)
        if group := query.get("group"):
            groups = groups.filter(pk=group)
        return groups, query

    def get(self, request):
        groups, query = self.scope(request)
        counts = Q(**date_filters(query, "enrollments__created_at__date"))
        confirmed = Q(enrollments__status=Enrollment.Status.APPROVED)
        rows = list(groups.annotate(
            requests=Count("enrollments", filter=counts),
            approved=Count("enrollments", filter=confirmed),
            approved_requests=Count("enrollments", filter=counts & confirmed),
        ).values("id", "name", "section_id", "section__name", "capacity", "requests", "approved", "approved_requests"))
        totals = {}
        for row in rows:
            row["occupancy"] = round(100 * row["approved"] / row["capacity"])
            section = totals.setdefault(row["section_id"], {
                "id": row["section_id"], "name": row["section__name"], "requests": 0,
            })
            section["requests"] += row["requests"]
        result = {
            "groups": rows,
            "sections": sorted(totals.values(), key=lambda row: (-row["requests"], row["name"])),
            "requests": sum(row["requests"] for row in rows),
        }
        if query["analytics"]:
            result["analytics"] = report_analytics(groups, query)
        return Response(result)


class ExportView(ReportsView):
    def get(self, request):
        groups, query = self.scope(request)
        enrollments = Enrollment.objects.filter(group__in=groups).select_related(
            "participant", "family_member", "group__section",
        )
        kind = request.query_params.get("kind")
        if kind == "attendance":
            fields = ["Секция", "Группа", "Дата", "Начало", "Участник", "Посещаемость"]
            attendance = Attendance.objects.filter(
                training__group__in=groups, **date_filters(query, "training__date"),
            ).select_related(
                "training__group__section", "enrollment__participant", "enrollment__family_member",
            ).order_by("training__date", "training__starts_at", "pk")
            rows = (
                (item.training.group.section.name, item.training.group.name, item.training.date,
                 item.training.starts_at, participant_name(item.enrollment), "Присутствовал" if item.present else "Отсутствовал")
                for item in attendance.iterator()
            )
        elif kind in {"participants", "applications"}:
            fields = ["Секция", "Группа", "Участник", "Аккаунт", "Статус", "Дата подачи"]
            if kind == "participants":
                enrollments = enrollments.filter(status=Enrollment.Status.APPROVED)
            enrollments = enrollments.filter(**date_filters(query, "created_at__date"))
            rows = (
                (item.group.section.name, item.group.name, participant_name(item), item.participant.username,
                 item.get_status_display(), timezone.localtime(item.created_at).strftime("%d.%m.%Y %H:%M"))
                for item in enrollments.iterator()
            )
        else:
            raise serializers.ValidationError({"kind": "Выберите таблицу для выгрузки."})
        return FileResponse(workbook(fields, rows), as_attachment=True, filename=f"{kind}.xlsx",
                            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
SHEET = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def workbook(fields, rows):
    """Write a one-sheet XLSX with inline text cells, including user-entered values."""
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", f'''<Types xmlns="{PACKAGE}/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>''')
        for part, kind, target in (
            ("_rels/.rels", "officeDocument", "xl/workbook.xml"),
            ("xl/_rels/workbook.xml.rels", "worksheet", "worksheets/sheet1.xml"),
        ):
            archive.writestr(part, f'<Relationships xmlns="{PACKAGE}/relationships">'
                                  f'<Relationship Id="rId1" Type="{OFFICE}/{kind}" Target="{target}"/></Relationships>')
        archive.writestr("xl/workbook.xml", f'<workbook xmlns="{SHEET}" xmlns:r="{OFFICE}">'
                                             '<sheets><sheet name="Отчёт" sheetId="1" r:id="rId1"/></sheets></workbook>')
        with archive.open("xl/worksheets/sheet1.xml", "w") as stream:
            stream.write(f'<worksheet xmlns="{SHEET}"><sheetData>'.encode())
            for row in chain([fields], rows):
                cells = []
                for value in row:
                    clean = sub(r"[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]", "", str(value))
                    cells.append(f'<c t="inlineStr"><is><t xml:space="preserve">{escape(clean)}</t></is></c>')
                stream.write(("<row>" + "".join(cells) + "</row>").encode())
            stream.write(b"</sheetData></worksheet>")
    buffer.seek(0)
    return buffer
