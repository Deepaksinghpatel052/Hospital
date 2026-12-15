from django.core.management import BaseCommand, call_command


class Command(BaseCommand):
    help = "Restore all demo data to the seeded state (same as seed_demo)."

    def handle(self, *args, **opts):
        call_command("seed_demo", verbosity=opts.get("verbosity", 1))
