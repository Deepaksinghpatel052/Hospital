from pathlib import Path

from django.core.files import File
from django.core.management import BaseCommand, CommandError

from core.models import HospitalSettings


class Command(BaseCommand):
    help = 'Rebrand the demo: brand_demo --name "Sunrise Hospital" --city Pune --beds 80 --logo path --phone "020-..."'

    def add_arguments(self, p):
        for a in ["name", "city", "logo", "phone", "emergency", "whatsapp", "email", "tagline", "address", "color", "partner"]:
            p.add_argument(f"--{a}")
        p.add_argument("--beds", type=int)

    def handle(self, *args, **o):
        hs = HospitalSettings.get()
        mapping = {"name": "name", "city": "city", "phone": "phone", "emergency": "emergency_number", "whatsapp": "whatsapp",
                   "email": "email", "tagline": "tagline", "address": "address", "color": "primary_color",
                   "beds": "bed_count", "partner": "partner_name"}
        for opt, field in mapping.items():
            if o.get(opt) not in (None, ""):
                setattr(hs, field, o[opt])
        if o.get("city") and not o.get("address"):
            hs.address = f"Sample address, {o['city']} (fictional)"
        if o.get("logo"):
            path = Path(o["logo"])
            if not path.exists():
                raise CommandError(f"Logo not found: {path}")
            with open(path, "rb") as f:
                hs.logo.save(path.name, File(f), save=False)
        hs.save()
        from assistant.models import KnowledgeDoc
        for d in KnowledgeDoc.objects.filter(category="Contact"):
            d.text = (f"{hs.name}, {hs.address}. Phone {hs.phone}. 24x7 Emergency {hs.emergency_number}. "
                      f"WhatsApp {hs.whatsapp}. Email {hs.email}. Ambulance: call 108 or our emergency number.")
            d.save()
        self.stdout.write(self.style.SUCCESS(f"Rebranded as {hs.name}, {hs.city} ({hs.bed_count} beds)."))
