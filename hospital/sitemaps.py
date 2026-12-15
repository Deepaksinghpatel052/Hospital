from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Department, Doctor


class StaticSitemap(Sitemap):
    def items(self):
        return ["website:home", "website:departments", "website:doctors", "website:packages", "website:contact", "website:book"]

    def location(self, item):
        return reverse(item)


class DepartmentSitemap(Sitemap):
    def items(self):
        return Department.objects.all()

    def location(self, obj):
        return reverse("website:department", args=[obj.slug])


class DoctorSitemap(Sitemap):
    def items(self):
        return Doctor.objects.filter(active=True)

    def location(self, obj):
        return reverse("website:doctor", args=[obj.slug])


SITEMAPS = {"static": StaticSitemap, "departments": DepartmentSitemap, "doctors": DoctorSitemap}
